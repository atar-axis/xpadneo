// SPDX-License-Identifier: GPL-2.0-only

/*
 * xpadneo core device helpers
 *
 * Copyright (c) 2021 Kai Krakow <kai@kaishome.de>
 */

#include <linux/delay.h>
#include <linux/module.h>

#include "xpadneo.h"

#ifndef USB_VENDOR_ID_MICROSOFT
#define USB_VENDOR_ID_MICROSOFT 0x045e
#endif

int xpadneo_device_output_report(struct hid_device *hdev, __u8 *buf, size_t len, bool uses_hogp)
{
	struct xpadneo_rumble_report *r = (struct xpadneo_rumble_report *)buf;

	xpadneo_debug_hid_report(hdev, HID_OUTPUT_REPORT, buf, len);

	/*
	 * Some BLE controllers (e.g. XBE2 0x0B22) require a GATT Write Request
	 * (acknowledged) rather than the unacknowledged GATT Write Command that
	 * hid_hw_output_report sends. Use hid_hw_raw_request with HID_OUTPUT_REPORT
	 * and HID_REQ_SET_REPORT to force the acknowledged path for these devices.
	 *
	 * For non-HOGP devices, add a 20ms delay after the report is sent to
	 * give the device time to process the report before the next one is sent.
	 */
	if (uses_hogp) {
		return hid_hw_raw_request(hdev, r->report_id, buf, len,
					  HID_OUTPUT_REPORT, HID_REQ_SET_REPORT);
	} else {
		int ret = hid_hw_output_report(hdev, buf, len);

		msleep(20);
		return ret;
	}
}

void xpadneo_device_missing(struct xpadneo_devdata *xdata, u32 flag)
{
	struct hid_device *hdev = xdata->hdev;

	if ((xdata->missing_reported & flag) == 0) {
		xdata->missing_reported |= flag;
		switch (flag) {
		case XPADNEO_MISSING_CONSUMER:
			hid_err(hdev, "consumer control not detected\n");
			break;
		case XPADNEO_MISSING_GAMEPAD:
			hid_err(hdev, "gamepad not detected\n");
			break;
		case XPADNEO_MISSING_KEYBOARD:
			hid_err(hdev, "keyboard not detected\n");
			break;
		default:
			hid_err(hdev, "unexpected subdevice missing: %d\n", flag);
		}
	}

}

static inline void sync_device(struct xpadneo_subdevice *subdev)
{
	if (subdev->idev && subdev->sync) {
		subdev->sync = false;
		input_sync(subdev->idev);
	}
}

void xpadneo_device_report(struct hid_device *hdev, struct hid_report *report)
{
	struct xpadneo_devdata *xdata = hid_get_drvdata(hdev);

	sync_device(&xdata->consumer);
	sync_device(&xdata->gamepad);
	sync_device(&xdata->keyboard);
	sync_device(&xdata->mouse);
}

/*
 * XBE2: Split the combined paddle usage (Assign Selection) into four single-bit
 * buttons 0x15..0x18 in their own gamepad collection, exactly like the mainline
 * HID-BPF program "Microsoft__Xbox-Elite-2" does. This way, we always see the
 * same layout, no matter if the program is attached or not. The report layout
 * itself does not change.
 */
#define XBE2_RSIZE 464
#define XBE2_PADDLES_OFFSET 211

static void fixup_xbe2_paddles(struct hid_device *hdev, __u8 *rdesc, unsigned int rsize)
{
	static const __u8 combined[] = {
		0x0A, 0x99, 0x00,	/* Usage(Media Select Security) */
		0x15, 0x00,	/* Logical Minimum(0) */
		0x26, 0xFF, 0x00,	/* Logical Maximum(255) */
		0x95, 0x01,	/* Report Count(1) */
		0x75, 0x04,	/* Report Size(4) */
		0x81, 0x02,	/* Input(Data,Var,Abs) */
		0x15, 0x00,	/* Logical Minimum(0) */
		0x25, 0x00,	/* Logical Maximum(0) */
		0x95, 0x01,	/* Report Count(1) */
		0x75, 0x04,	/* Report Size(4) */
		0x81, 0x03,	/* Input(Cnst,Var,Abs) */
		0x0A, 0x81, 0x00,	/* Usage(Assign Selection) */
		0x15, 0x00,	/* Logical Minimum(0) */
		0x26, 0xFF, 0x00,	/* Logical Maximum(255) */
		0x95, 0x01,	/* Report Count(1) */
		0x75, 0x04,	/* Report Size(4) */
		0x81, 0x02,	/* Input(Data,Var,Abs) */
	};
	static const __u8 split[] = {
		0x0A, 0x99, 0x00,	/* Usage(Media Select Security) */
		0x15, 0x00,	/* Logical Minimum(0) */
		0x26, 0xFF, 0x00,	/* Logical Maximum(255) */
		0x95, 0x01,	/* Report Count(1) */
		0x75, 0x04,	/* Report Size(4) */
		0x81, 0x02,	/* Input(Data,Var,Abs) */
		0x25, 0x01,	/* Logical Maximum(1) */
		0x95, 0x04,	/* Report Count(4) */
		0x75, 0x01,	/* Report Size(1) */
		0x81, 0x03,	/* Input(Cnst,Var,Abs) */
		0xC0,	/* End Collection (Consumer Control) */
		0x05, 0x01,	/* Usage Page(Generic Desktop) */
		0x0A, 0x05, 0x00,	/* Usage(Game Pad) */
		0xA1, 0x01,	/* Collection(Application) */
		0x05, 0x09,	/* Usage Page(Button) */
		0x19, 0x15,	/* Usage Minimum(0x15) */
		0x29, 0x18,	/* Usage Maximum(0x18) */
		0x81, 0x02,	/* Input(Data,Var,Abs) */
	};

	BUILD_BUG_ON(sizeof(combined) != sizeof(split));

	if (rsize != XBE2_RSIZE ||
	    memcmp(rdesc + XBE2_PADDLES_OFFSET, combined, sizeof(combined)))
		return;

	hid_notice(hdev, "fixing up paddle buttons\n");
	memcpy(rdesc + XBE2_PADDLES_OFFSET, split, sizeof(split));
}

/*
 * Third-party controllers in Xbox Bluetooth mode which identify as the Xbox
 * One S (045E:02E0). The genuine controller reports "Xbox Wireless
 * Controller", which is why it is not listed here.
 */
static const char * const third_party_02e0_names[] = {
	"8BitDo Pro 2",
	"8BitDo SN30 Pro+",
	"8Bitdo SN30 Pro",
	"8Bitdo SF30 Pro",
	"8BitDo Zero 2 gamepad",
	"8BitDo M30 gamepad",
	"GuliKit Controller XW",
};

/* GameSir controllers which name themselves "Xbox Wireless Controller" */
static const char * const gamesir_02e0_ouis[] = {
	"A0:5A:5D",
	"E4:17:D8",
};

/* GuliKit Controller XW revisions with rumble quirks in the quirks table */
static const char * const gulikit_known_ouis[] = {
	"98:B6:EA",
	"98:B6:EC",
};

static bool match_oui(const char *uniq, const char * const *ouis, size_t count)
{
	for (size_t i = 0; i < count; i++)
		if (strncasecmp(ouis[i], uniq, 8) == 0)
			return true;
	return false;
}

/*
 * SDL3's HIDAPI Xbox One driver claims 045E:02E0 over Bluetooth and applies
 * a mapping made for the genuine Xbox One S, which has no Guide button on
 * the gamepad. The third-party controllers above do, so their Guide, left
 * stick and right stick buttons end up shifted. Identify them, and the Xbox
 * One S in all its Bluetooth modes, as the Xbox One 1697 (0x02DD): it was
 * USB-only, so SDL has no Bluetooth mapping for it, falls back to evdev and
 * maps the buttons by their key codes. Steam still sees an Xbox One
 * controller.
 *
 * This is separate from enable_pid_spoof, which spoofs every controller as
 * an Xbox 360 controller and leaves this alone.
 */
static void fixup_xbox_one_identity(struct xpadneo_devdata *xdata)
{
	struct hid_device *hdev = xdata->hdev;
	bool third_party = false;

	if (xpadneo_param_enable_pid_spoof() || hdev->bus != BUS_BLUETOOTH ||
	    xdata->original_vendor != USB_VENDOR_ID_MICROSOFT)
		return;

	if (xdata->original_product == 0x02E0) {
		if (match_oui(hdev->uniq, gamesir_02e0_ouis, ARRAY_SIZE(gamesir_02e0_ouis))) {
			hid_notice(hdev, "GameSir controller detected\n");
			third_party = true;
		}

		for (size_t i = 0; i < ARRAY_SIZE(third_party_02e0_names); i++) {
			if (strcmp(hdev->name, third_party_02e0_names[i]) == 0) {
				hid_notice(hdev, "%s detected\n", hdev->name);
				third_party = true;
				break;
			}
		}

		/* the X and Y buttons of the 8BitDo M30 are labelled the other way around */
		if (strcmp(hdev->name, "8BitDo M30 gamepad") == 0)
			xdata->quirks |= XPADNEO_QUIRK_SWAP_XY;

		/*
		 * Revisions not in the quirks table: without NO_PULSE, the
		 * welcome rumble leaves the motors running, so treat them as
		 * simple clones.
		 */
		if (strcmp(hdev->name, "GuliKit Controller XW") == 0 &&
		    !match_oui(hdev->uniq, gulikit_known_ouis, ARRAY_SIZE(gulikit_known_ouis)))
			xdata->quirks |= XPADNEO_QUIRK_SIMPLE_CLONE;

		if (third_party)
			strscpy(hdev->name, "Xbox Wireless Controller", sizeof(hdev->name));
	} else if (xdata->original_product != 0x02FD && xdata->original_product != 0x0B20) {
		return;
	}

	hid_notice(hdev, "identifying as Xbox One 1697 (0x02DD) to keep SDL HIDAPI from remapping\n");
	hdev->product = 0x02DD;
}

const __u8 *xpadneo_device_report_fixup(struct hid_device *hdev, __u8 *rdesc, unsigned int *rsize)
{
	struct xpadneo_devdata *xdata = hid_get_drvdata(hdev);

	/* preserve the original descriptor size for post-parse quirk heuristics */
	xdata->original_rsize = *rsize;

	/* log size/CRC and optionally hex-dump before any in-place patches */
	xpadneo_debug_descriptor(xdata, rdesc, *rsize);

	/* fixup trailing NUL byte */
	if (*rsize >= 2 && rdesc[*rsize - 2] == 0xC0 && rdesc[*rsize - 1] == 0x00) {
		hid_notice(hdev, "fixing up report descriptor size\n");
		*rsize -= 1;
	} else if (*rsize >= 2 && rdesc[*rsize - 2] == 0x00 && rdesc[*rsize - 1] == 0xC0) {
		/*
		 * Elite Series 2 (0x0B05) on old firmware writes a NUL where the
		 * first of the two closing End Collection items belongs. Both
		 * bytes are needed to close the open collections, so replace the
		 * NUL instead of shrinking the descriptor.
		 */
		hid_notice(hdev, "fixing up report descriptor NUL before end collection\n");
		rdesc[*rsize - 2] = 0xC0;
	}

	/*
	 * Some cached Xbox One S 1708 Linux-mode descriptors are truncated to
	 * 306 bytes, sometimes followed by a trailing NUL byte. The rumble
	 * report (ID 3) definition is cut off mid-item after "Usage(Loop
	 * Count) / Logical Minimum(0)" (rdesc[302..305] = 09 7C 15 00). The
	 * HID parser aborts because the preceding Logical collection and the
	 * outer Application collection are never closed.
	 *
	 * Grow the descriptor instead of dropping the field: keep the already
	 * present "Usage(Loop Count) / Logical Minimum(0)" and append the
	 * missing bytes from the equivalent, correctly terminated 334-byte
	 * descriptor of the same controller mode (crc16 0x4154). This also
	 * preserves the following report ID 4 definition that is present in
	 * the complete descriptor.
	 */
	if ((*rsize == 306 || (*rsize == 307 && rdesc[306] == 0x00)) &&
	    rdesc[224] == 0xC0 &&
	    rdesc[225] == 0x05 && rdesc[226] == 0x0F &&
	    rdesc[227] == 0x09 && rdesc[228] == 0x21 &&
	    rdesc[229] == 0x85 && rdesc[230] == 0x03 &&
	    rdesc[231] == 0xA1 && rdesc[232] == 0x02 &&
	    rdesc[298] == 0x65 && rdesc[299] == 0x00 &&
	    rdesc[300] == 0x55 && rdesc[301] == 0x00 &&
	    rdesc[302] == 0x09 && rdesc[303] == 0x7C &&
	    rdesc[304] == 0x15 && rdesc[305] == 0x00) {
		static const __u8 loop_count_tail[] = {
			0x26, 0xFF, 0x00,	/* Logical Maximum(255) */
			0x75, 0x08,	/* Report Size(8) */
			0x95, 0x01,	/* Report Count(1) */
			0x91, 0x02,	/* Output(Data,Var,Abs) */
			0xC0,	/* End Collection (Logical) */
			0x85, 0x04,	/* Report ID(4) */
			0x05, 0x06,	/* Usage Page(Generic Dev Ctrls) */
			0x09, 0x20,	/* Usage(Battery Strength) */
			0x15, 0x00,	/* Logical Minimum(0) */
			0x26, 0xFF, 0x00,	/* Logical Maximum(255) */
			0x75, 0x08,	/* Report Size(8) */
			0x95, 0x01,	/* Report Count(1) */
			0x81, 0x02,	/* Input(Data,Var,Abs) */
			0xC0,	/* End Collection (Application) */
		};
		unsigned int truncated_rsize = 306;
		unsigned int new_rsize = truncated_rsize + sizeof(loop_count_tail);
		__u8 *new_rdesc = devm_kzalloc(&hdev->dev, new_rsize, GFP_KERNEL);

		if (new_rdesc) {
			hid_notice(hdev, "fixing up truncated report descriptor\n");
			memcpy(new_rdesc, rdesc, truncated_rsize);
			memcpy(new_rdesc + truncated_rsize, loop_count_tail,
			       sizeof(loop_count_tail));
			rdesc = new_rdesc;
			*rsize = new_rsize;
		} else {
			hid_warn(hdev, "failed to grow truncated report descriptor\n");
		}
	}

	/* fixup reported axes for Xbox One S */
	if (*rsize >= 81) {
		if (rdesc[34] == 0x09 && rdesc[35] == 0x32) {
			hid_notice(hdev, "fixing up Rx axis\n");
			rdesc[35] = 0x33;	/* Z --> Rx */
		}
		if (rdesc[36] == 0x09 && rdesc[37] == 0x35) {
			hid_notice(hdev, "fixing up Ry axis\n");
			rdesc[37] = 0x34;	/* Rz --> Ry */
		}
		if (rdesc[52] == 0x05 && rdesc[53] == 0x02 &&
		    rdesc[54] == 0x09 && rdesc[55] == 0xC5) {
			hid_notice(hdev, "fixing up Z axis\n");
			rdesc[53] = 0x01;	/* Simulation -> Gendesk */
			rdesc[55] = 0x32;	/* Brake -> Z */
		}
		if (rdesc[77] == 0x05 && rdesc[78] == 0x02 &&
		    rdesc[79] == 0x09 && rdesc[80] == 0xC4) {
			hid_notice(hdev, "fixing up Rz axis\n");
			rdesc[78] = 0x01;	/* Simulation -> Gendesk */
			rdesc[80] = 0x35;	/* Accelerator -> Rz */
		}
		/* both triggers share one Simulation page declaration */
		if (rdesc[41] == 0x05 && rdesc[42] == 0x02 &&
		    rdesc[43] == 0x09 && rdesc[44] == 0xC5 &&
		    rdesc[58] == 0x09 && rdesc[59] == 0xC4) {
			hid_notice(hdev, "fixing up Z axis\n");
			rdesc[42] = 0x01;	/* Simulation -> Gendesk */
			rdesc[44] = 0x32;	/* Brake -> Z */
			hid_notice(hdev, "fixing up Rz axis\n");
			rdesc[59] = 0x35;	/* Accelerator -> Rz */
		}
	}

	/* fixup reported button count for Xbox controllers in Linux mode */
	if (*rsize >= 164) {
		/*
		 * 12 buttons instead of 10: properly remap the
		 * Xbox button (button 11)
		 * Share button (button 12)
		 */
		if (rdesc[140] == 0x05 && rdesc[141] == 0x09 &&
		    rdesc[144] == 0x29 && rdesc[145] == 0x0F &&
		    rdesc[152] == 0x95 && rdesc[153] == 0x0F &&
		    rdesc[162] == 0x95 && rdesc[163] == 0x01) {
			hid_notice(hdev, "fixing up button mapping\n");
			xdata->quirks |= XPADNEO_QUIRK_LINUX_BUTTONS;
			rdesc[145] = 0x0C;	/* 15 buttons -> 12 buttons */
			rdesc[153] = 0x0C;	/* 15 bits -> 12 bits buttons */
			rdesc[163] = 0x04;	/* 1 bit -> 4 bits constants */
		}
	}

	/*
	 * Newer descriptors pack the sparse button word plus a trailing bit:
	 * the trailing field must stay 1 bit wide because the first output
	 * item of report 3 inherits the report count and would grow.
	 */
	if (*rsize >= 111 &&
	    rdesc[87] == 0x05 && rdesc[88] == 0x09 &&
	    rdesc[89] == 0x19 && rdesc[90] == 0x01 &&
	    rdesc[91] == 0x29 && rdesc[92] == 0x0F &&
	    rdesc[101] == 0x95 && rdesc[102] == 0x0F &&
	    rdesc[103] == 0x75 && rdesc[104] == 0x01 &&
	    rdesc[105] == 0x81 && rdesc[106] == 0x02) {
		bool padded = rdesc[107] == 0x95 && rdesc[108] == 0x01 &&
			      rdesc[109] == 0x81 && rdesc[110] == 0x03;
		bool record = *rsize >= 115 &&
			      rdesc[107] == 0x05 && rdesc[108] == 0x0C &&
			      rdesc[109] == 0x09 && rdesc[110] == 0xB2 &&
			      rdesc[111] == 0x95 && rdesc[112] == 0x01 &&
			      rdesc[113] == 0x81 && rdesc[114] == 0x02;

		if (padded || record) {
			hid_notice(hdev, "fixing up button mapping\n");
			rdesc[92] = 0x0C;	/* 15 buttons -> 12 buttons */
			rdesc[102] = 0x0C;	/* 15 bits -> 12 bits buttons */
			if (record)
				rdesc[114] = 0x03;	/* Consumer Record -> constant */
			xdata->quirks |= XPADNEO_QUIRK_LINUX_BUTTONS;
		}
	}

	fixup_xbe2_paddles(hdev, rdesc, *rsize);
	fixup_xbox_one_identity(xdata);

	return rdesc;
}

ETC_PREFIX ?= /etc
DOC_PREFIX ?= /usr/share/doc/xpadneo
META_PREFIX ?= /usr/share/metainfo

MODPROBE_CONFS := xpadneo.conf
UDEV_RULES := 60-xpadneo.rules 70-xpadneo-disable-hidraw.rules
DOC_SRCS := NEWS.md $(filter-out docs/AGENTS.md,$(wildcard docs/[0-9A-Z]*.md))
DOCS := $(notdir $(DOC_SRCS))
DKMS_SRCS := dkms.conf src/Makefile $(patsubst hid-xpadneo/%,%,$(wildcard hid-xpadneo/src/xpadneo/*.[ch]))
DKMS_SCRIPTS := dkms.post_install dkms.post_remove

ifeq ($(PREFIX),)
  DKMS ?= dkms
else
  $(warning Installing to prefix, dkms commands will not be run!)
  DKMS ?= : SKIPPING dkms
endif

ifeq ($(PREFIX),)
  UDEVADM ?= udevadm
else
  $(warning Installing to prefix, udevadm commands will not be run!)
  UDEVADM ?= : SKIPPING udevadm
endif

ifneq ($(PREFIX),)
  ifneq ($(filter dkms-install,$(MAKECMDGOALS)),)
    $(error Installing to prefix, dkms-install is not supported!)
  endif
endif

all: build

help:
	@echo "Targets:"
	@echo "help              This help"
	@echo "build             Prepare the package for DKMS deployment"
	@echo "clangd-lsp        Generate compile_commands.json for clangd (requires bear)"
	@echo "install           Install the package, documentation and DKMS source code"
	@echo "dkms-install      Run install, then build and install the module via DKMS"
	@echo "uninstall         Uninstall the package, documentation and DKMS source code"
	@echo "install-all       Install everything including optional targets"
	@echo
	@echo "Optional targets:"
	@echo "install-metainfo  Install appstream metainfo"
	@echo
	@echo "Variables:"
	@echo "PREFIX            Install files into this prefix"
	@echo "DOC_PREFIX        Install doc files relative to the prefix (defaults to /usr/share/doc/xpadneo)"
	@echo "ETC_PREFIX        Install etc files relative to the prefix (defaults to /etc)"
	@echo "META_PREFIX       Install metainfo files relative to the prefix (defaults to /usr/share/metainfo)"
	@echo
	@echo "Using PREFIX requires handling dkms commands in your package script."

.PHONY: build clangd-lsp install dkms-install uninstall install-all install-metainfo help

.INTERMEDIATE: VERSION

VERSION:
	{ [ -n "$(VERSION)" ] && echo $(VERSION) || git describe --tags --dirty; } >$@

build: VERSION
	$(MAKE) VERSION="$(shell cat VERSION)" -C hid-xpadneo dkms.conf

clangd-lsp: compile_commands.json
install-all: install install-metainfo

install: build
	mkdir -p $(PREFIX)$(ETC_PREFIX)/modprobe.d $(PREFIX)$(ETC_PREFIX)/udev/rules.d $(PREFIX)$(DOC_PREFIX)
	install -D -m 0644 -t $(PREFIX)$(ETC_PREFIX)/modprobe.d $(MODPROBE_CONFS:%=hid-xpadneo/etc-modprobe.d/%)
	install -D -m 0644 -t $(PREFIX)$(ETC_PREFIX)/udev/rules.d $(UDEV_RULES:%=hid-xpadneo/etc-udev-rules.d/%)
	install -D -m 0644 -t $(PREFIX)$(DOC_PREFIX) $(DOC_SRCS)
	$(UDEVADM) control --reload
	for f in $(DKMS_SRCS); do install -D -m 0644 "hid-xpadneo/$$f" "$(PREFIX)/usr/src/hid-xpadneo-$(shell cat VERSION)/$$f" || exit; done
	install -D -m 0755 -t "$(PREFIX)/usr/src/hid-xpadneo-$(shell cat VERSION)" $(DKMS_SCRIPTS:%=hid-xpadneo/%)
	$(DKMS) add "hid-xpadneo/$(shell cat VERSION)"

dkms-install: install
	$(DKMS) build "hid-xpadneo/$(shell cat VERSION)"
	$(DKMS) install "hid-xpadneo/$(shell cat VERSION)"

install-metainfo:
	install -D -m 0644 -t $(PREFIX)$(META_PREFIX) io.github.atar_axis.xpadneo.metainfo.xml

uninstall: VERSION
	$(DKMS) remove "hid-xpadneo/$(shell cat VERSION)" --all || echo "dkms: remove failed: ignored"
	rm -Rf "$(PREFIX)/usr/src/hid-xpadneo-$(shell cat VERSION)"
	rm -f $(DOCS:%=$(PREFIX)$(DOC_PREFIX)/%)
	rm -f $(UDEV_RULES:%=$(PREFIX)$(ETC_PREFIX)/udev/rules.d/%)
	rm -f $(MODPROBE_CONFS:%=$(PREFIX)$(ETC_PREFIX)/modprobe.d/%)
	rm -f $(PREFIX)$(META_PREFIX)/io.github.atar_axis.xpadneo.metainfo.xml
	rmdir --ignore-fail-on-non-empty -p $(PREFIX)$(ETC_PREFIX)/modprobe.d $(PREFIX)$(ETC_PREFIX)/udev/rules.d $(PREFIX)$(DOC_PREFIX)
	$(UDEVADM) control --reload

compile_commands.json: build
	bear -- $(MAKE) -C hid-xpadneo clean modules

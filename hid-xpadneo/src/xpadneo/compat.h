/* SPDX-License-Identifier: GPL-2.0-only */

/*
 * xpadneo kernel compatibility helpers
 *
 * Copyright (c) 2020 Kai Krakow <kai@kaishome.de>
 */

#ifndef COMPAT_H
#define COMPAT_H

#include <linux/spinlock.h>
#include <linux/version.h>

/* v6.5: guard() and scoped_guard() from linux/cleanup.h, only used for spinlock_irqsave */
#ifndef scoped_guard
struct xpadneo_spinlock_guard {
	spinlock_t *lock;
	unsigned long flags;
};

static inline struct xpadneo_spinlock_guard xpadneo_spinlock_guard_lock(spinlock_t *lock)
{
	struct xpadneo_spinlock_guard guard = { .lock = lock };

	spin_lock_irqsave(guard.lock, guard.flags);
	return guard;
}

static inline void xpadneo_spinlock_guard_unlock(struct xpadneo_spinlock_guard *guard)
{
	spin_unlock_irqrestore(guard->lock, guard->flags);
}

#define __xpadneo_guard_spinlock_irqsave(var, lock) \
	struct xpadneo_spinlock_guard var \
	__attribute__((cleanup(xpadneo_spinlock_guard_unlock))) = xpadneo_spinlock_guard_lock(lock)

/* guard(spinlock_irqsave)(&lock) holds the lock until the end of the scope */
#define xpadneo_guard_spinlock_irqsave(lock) \
	__xpadneo_guard_spinlock_irqsave(__UNIQUE_ID(guard), lock)
#define guard(name) xpadneo_guard_##name

/* scoped_guard(spinlock_irqsave, &lock) holds the lock for the following statement */
#define xpadneo_scoped_guard_spinlock_irqsave(lock) \
	for (__xpadneo_guard_spinlock_irqsave(__guard, lock), *__done = NULL; !__done; \
	     __done = (void *)1)
#define scoped_guard(name, args...) xpadneo_scoped_guard_##name(args)
#endif

/* v4.19: ida_simple_{get,remove}() have been replaced */
#if KERNEL_VERSION(4, 19, 0) >= LINUX_VERSION_CODE
#define ida_alloc(a, f) ida_simple_get((a), 0, 0, (f))
#define ida_free(a, f) ida_simple_remove((a), (f))
#endif

/* v6.15: del_timer_sync() renamed to timer_delete_sync() */
#if KERNEL_VERSION(6, 15, 0) > LINUX_VERSION_CODE
#define timer_delete_sync(t) del_timer_sync(t)
#endif

/* v6.16: from_timer() renamed to timer_container_of() */
#ifndef timer_container_of
#define timer_container_of(v, c, t) from_timer(v, c, t)
#endif

/* Profile usage code for kernel < 6.0-rc1 */
#ifndef ABS_PROFILE
#define ABS_PROFILE 0x21
#endif

/* Paddle usage codes for kernel < 6.17 */
#ifndef BTN_GRIPL
#define BTN_GRIPL  0x224
#define BTN_GRIPR  0x225
#define BTN_GRIPL2 0x226
#define BTN_GRIPR2 0x227
#endif

#if KERNEL_VERSION(6, 12, 0) > LINUX_VERSION_CODE
static inline u8 *xpadneo_device_report_fixup_compat(struct hid_device *hdev, u8 *rdesc,
						     unsigned int *rsize)
{
	return (u8 *)xpadneo_device_report_fixup(hdev, rdesc, rsize);
}
#else
#define xpadneo_device_report_fixup_compat xpadneo_device_report_fixup
#endif

#endif

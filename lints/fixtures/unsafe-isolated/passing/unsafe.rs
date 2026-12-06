//! Passing fixture: unsafe is confined to platform/ with a SAFETY invariant,
//! and the rest of the workspace carries forbid(unsafe_code).
//! PLAYBOOK_CLI_RUST.md §10.2.

/// # Safety
/// `ptr` must point to a valid, aligned `u32` for the duration of the call.
pub unsafe fn read_u32(ptr: *const u32) -> u32 {
    // SAFETY: the caller upholds the validity contract above.
    unsafe { *ptr }
}

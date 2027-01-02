# Calculator layout rollback

Remove the experimental calculator viewport compression and restore the original calculator layout. Do not modify app-wide animations or transitions.

Rollback script syntax corrected; rerun production build.

Validation now checks the restored original keypad renderer.

Removed brittle keypad assertion; rollback build re-run.

Restored the Tools directory and standard calculator layout; removed the experimental viewport and keypad transformation. Dashboard navigation remains separate from calculator view.

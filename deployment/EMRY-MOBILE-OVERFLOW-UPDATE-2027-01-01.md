# Emry and mobile viewport update

The Cloudflare Pages build applies `patch-visual-motion-overflow.py` after the existing mobile design-system patch. It replaces the magnifier/clock motif with an original orbital research mark, adds layered continuous motion with reduced-motion support, and applies responsive width containment to the app shell and dynamic views.

Validation: the patch checks the floating and in-library Emry SVGs and required overflow guards. Final deployment validation is recorded in Cloudflare Pages build logs.

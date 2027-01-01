# Research sync build retry

The release build patch now targets the live WebSocket client's current message-handler structure. The retry must run the ordered live-sync, shared-library, performance, and research-sync patches, followed by JavaScript syntax checks. A successful build confirms deployment only; two-session device acceptance is still required.

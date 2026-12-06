# WriteFlow AI for Linux

This lightweight Tauri shell opens the existing WriteFlow HTTPS web app in its
own desktop window. It uses the same account and backend as the web app and
requires an internet connection. It is not a system keyboard or an offline
editor.

## Build on Kali, Debian, or Ubuntu

Install Node.js/npm, Rust stable, and the Linux development dependencies listed
in the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/). On
Debian-based systems, Tauri requires WebKitGTK 4.1 and the listed GTK, SSL, and
build tools.

From this directory, run:

```sh
npm install
npm run build:linux
```

The `.deb` and `.AppImage` bundles are written under
`src-tauri/target/release/bundle/`.

The configured frontend URL is the current `sslip.io` HTTPS deployment. Change
`build.frontendDist` in `src-tauri/tauri.conf.json` when the production URL
changes. Test the generated package on each target distribution before
releasing it.

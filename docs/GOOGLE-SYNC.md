# Google account and bookmark sync

The browser uses Google's limited-input device authorization flow. Sign-in takes place in a browser on a phone or computer; Lantern never asks for a Google password and never embeds Google's sign-in page in its WebView.

Synchronization stores only Lantern bookmarks in the signed-in account's private Google Drive `appDataFolder`. It merges entries by URL. Local deletion is not propagated, and remote files are validated and merged before one local collection write. This is not Chrome Sync: Chrome bookmarks, passwords, browsing history, cookies, and site sessions are outside the feature.

## Google Cloud setup

1. Create or select a Google Cloud project and configure its audience. For a private setup used only by the project owner, choose Personal mode when it is available. For other accounts, use External and add each account as a test user while the app is in Testing. Google currently limits Personal mode to the project owner.
2. Enable the Google Drive API for the project.
3. Create an OAuth client for a TV or limited-input device. Use a client type Google currently provides for the target account and device flow. Device authorization is not available for every OAuth client type or every project; Google may require project eligibility or verification.
4. If using External / Testing with the Drive app-data scope, expect the refresh token to expire after 7 days. For ongoing use, follow the publishing and verification requirements shown for the project in Google Cloud.
5. In Lantern, open Tools, then Google account and bookmark sync, then Configure Google OAuth client. Enter the client ID. A client secret is optional for public limited-input clients; if Google issued one, enter it as well. The secret is stored encrypted using Android Keystore and is not part of the source or backup. Changing the client ID clears the saved account and old client secret.
6. Choose Sign in. On a phone or computer, open the verification address returned by Google, enter the displayed one-time code, and approve the requested account and Drive app-data access.
7. Choose Merge and sync bookmarks. Repeat on another Lantern installation using the same Google account and the same OAuth client / app identity. The app stores one cloud snapshot per installation and merges snapshots by URL, so simultaneous additions from separate installations are retained. Local deletions are not propagated.

If Google reports `unauthorized_client`, `access_denied`, or `invalid_scope`, confirm the client supports the device flow, the account is allowed by the selected audience, and Drive API is enabled. Do not share the device code or OAuth client secret.

Signing out clears the device's saved login first, then asks Google to revoke authorization. Google may revoke this account's grants to other OAuth clients in the same Cloud project as well. If the network request fails, the device remains signed out; remove the app from the Google account's security settings to retry revocation.

## Testing status and limitations

The code is compiled and the app is checked in an Android emulator; this does not verify a real Google authorization. A real Google authorization and Drive round trip cannot be verified until an owner-provided OAuth project/client is configured and an allowed account approves it. The projector is currently unavailable for installation testing. Device-bound tokens are encrypted with Android Keystore, excluded from Android backup, and may need a fresh login after reinstall or device reset.

The Drive `appDataFolder` is private to this application identity and is not visible as ordinary user files. Use the same OAuth client configuration on every installation that should share data. Bookmark merge is bounded by 200 bookmarks and 100 installation snapshots.

Official setup references: [OAuth app audience](https://support.google.com/cloud/answer/15549945), [OAuth device flow](https://developers.google.com/identity/protocols/oauth2/limited-input-device), and [Drive app data](https://developers.google.com/workspace/drive/api/guides/appdata).


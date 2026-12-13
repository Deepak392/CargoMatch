# Chennai to Bengaluru pilot

The dispatch desk supports local Chennai shipments and the Chennai to Bengaluru pilot. Dispatch still requires a recorded provider route, an accepted request, an operator-confirmed vehicle and a driver shift that covers the trip. Customer tracking is available on signed-in requests after an assignment is accepted and the driver starts sharing.

## Road routing

On the Windows development machine, build the graph from the public Tamil Nadu and Karnataka OpenStreetMap extracts.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/prepare-chennai-routing.ps1 -Intercity
```

Use these values in the local `.env` file and include `--profile dispatch` in Compose commands.

```dotenv
DISPATCH_GRAPH_DIR=./.dispatch-routing/chennai-bengaluru
DISPATCH_OSRM_URL=http://dispatch-router:5000
DISPATCH_INTERCITY_ENABLED=true
```

The graph stays on the Windows PC with its OpenStreetMap attribution and source checksums.

## Local pilot

Keep the Windows PC running CargoMatch during the test. Open [the dashboard](http://localhost:3000/dashboard) and [the dispatch desk](http://localhost:3000/admin/dispatch) on the PC. The iPhone uses the private driver check-in link through Tailscale. Keep both devices connected to the same Tailscale network.

```powershell
docker compose --profile dispatch --profile driver-https up -d --wait
```

The [driver gateway instructions](../README.md#driver-only-https-gateway) cover the private HTTPS address used for invitations. Keep the Google sign-in settings on the existing local dashboard origin.

## Browser notifications

On the PC, sign in and use **My dashboard → Browser notifications → Enable notifications**. Select **Send test notification** to verify delivery. The private iPhone link opens driver check-in. Customer alerts on iPhone need a separate HTTPS dashboard that can be added to the Home Screen.

## Locked-screen tracking on iPhone

On a Mac with Xcode and XcodeGen, run `xcodegen generate` from the `ios` directory. Open the generated project, choose an Apple development team and install the app on the pilot iPhone. A free Xcode Personal Team can be used for development testing on a connected device. Confirm code signing and the Background Modes location configuration in Xcode before the trip.

On the iPhone, check in and accept the offer in Safari, then paste the same private HTTPS link into **CargoMatch Driver**. Select **Load assignment**, select **Start sharing location** and grant location permission. Lock the iPhone and have a signed-in customer verify that the position and ETA continue to update with the phone moving. Stop sharing in the driver app at the end of the test. The customer’s position card expires when location updates stop, and the assignment clears the last position when dispatch marks the trip delivered.

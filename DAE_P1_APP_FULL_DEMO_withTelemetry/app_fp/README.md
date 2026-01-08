
# DAE P1 Live Telemetry Demo App

## Run
1) Install Expo Go on phone
2) `npm install`
3) `npx expo start`
4) Scan QR

## IMPORTANT
- Phone and PC must be on the same Wi-Fi.
- Edit `BASE_URL` in App.js to: `http://<PC_IP>:8000` (NOT localhost).

This app polls `/telemetry/latest` every 2 seconds.

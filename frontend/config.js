// Replace YOUR_LAPTOP_IP with your laptop's Wi-Fi IPv4 address (run `ipconfig`), e.g. http://192.168.1.4:8000
// The web build sets EXPO_PUBLIC_API_URL to the public server (see tools/build_hf_web.ps1).
export const API_URL = process.env.EXPO_PUBLIC_API_URL || "http://192.168.1.4:8000";

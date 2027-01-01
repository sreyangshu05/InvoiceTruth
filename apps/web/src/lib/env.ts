// Production traffic uses the same-origin Vercel /api rewrite so browser
// session cookies stay on the frontend origin. Local development can still
// point directly at a separately running API through VITE_API_BASE_URL.
const apiBaseUrl = import.meta.env.PROD
  ? ""
  : (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000");

if (apiBaseUrl.includes("secret") || apiBaseUrl.includes("password")) {
  throw new Error("Frontend environment values must not contain secrets");
}

export const env = {
  apiBaseUrl,
};

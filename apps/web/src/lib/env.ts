const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

if (apiBaseUrl.includes("secret") || apiBaseUrl.includes("password")) {
  throw new Error("Frontend environment values must not contain secrets");
}

export const env = {
  apiBaseUrl,
};

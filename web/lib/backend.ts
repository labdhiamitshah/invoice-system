// Vercel sets API_INTERNAL_URL (see vercel.json).
export const BACKEND_URL = (process.env.API_INTERNAL_URL ?? process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

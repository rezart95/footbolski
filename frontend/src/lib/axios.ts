import axios from "axios";
import { useSessionStore } from "../store/session.store";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1",
  headers: {
    "Content-Type": "application/json"
  }
});

const EVENT_PATH = /^\/?events\/([0-9a-f-]{36})(?:\/|$)/i;

// Attach this device's credentials. Both headers only ever go to our own API
// (this instance's baseURL); the server decides what they unlock.
api.interceptors.request.use((config) => {
  const { adminKey, eventTokens } = useSessionStore.getState();
  if (adminKey) config.headers.set("X-Admin-Key", adminKey);
  const eventId = config.url?.match(EVENT_PATH)?.[1];
  const token = eventId ? eventTokens[eventId] : undefined;
  if (token) config.headers.set("X-Event-Token", token);
  return config;
});

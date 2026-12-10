import { create } from "zustand";

interface SessionState {
  sessionName: string;
  setSessionName: (name: string) => void;
  hasJoinedWhatsapp: boolean;
  setHasJoinedWhatsapp: (joined: boolean) => void;
  /** The squad admins' key, typed once on the Admin page. Sent as
   * `X-Admin-Key`; empty when this device hasn't been unlocked. */
  adminKey: string;
  setAdminKey: (key: string) => void;
  /** Organiser tokens for the matches created on this device, by event id.
   * Sent as `X-Event-Token` on that event's requests. */
  eventTokens: Record<string, string>;
  setEventToken: (eventId: string, token: string) => void;
}

const storedName = localStorage.getItem("session_name") ?? "";
const storedJoinedWhatsapp = localStorage.getItem("has_joined_whatsapp") === "true";
const storedAdminKey = localStorage.getItem("admin_key") ?? "";

function readEventTokens(): Record<string, string> {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem("event_tokens") ?? "{}");
    return parsed && typeof parsed === "object" ? (parsed as Record<string, string>) : {};
  } catch {
    return {};
  }
}

export const useSessionStore = create<SessionState>((set, get) => ({
  sessionName: storedName,
  setSessionName: (name) => {
    localStorage.setItem("session_name", name);
    set({ sessionName: name });
  },
  hasJoinedWhatsapp: storedJoinedWhatsapp,
  setHasJoinedWhatsapp: (joined) => {
    localStorage.setItem("has_joined_whatsapp", String(joined));
    set({ hasJoinedWhatsapp: joined });
  },
  adminKey: storedAdminKey,
  setAdminKey: (key) => {
    const trimmed = key.trim();
    if (trimmed) localStorage.setItem("admin_key", trimmed);
    else localStorage.removeItem("admin_key");
    set({ adminKey: trimmed });
  },
  eventTokens: readEventTokens(),
  setEventToken: (eventId, token) => {
    const eventTokens = { ...get().eventTokens, [eventId]: token };
    localStorage.setItem("event_tokens", JSON.stringify(eventTokens));
    set({ eventTokens });
  }
}));

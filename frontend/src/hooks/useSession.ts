import { useMemo } from "react";
import { useSessionStore } from "../store/session.store";

export function useSession() {
  const sessionName = useSessionStore((state) => state.sessionName);
  const setSessionName = useSessionStore((state) => state.setSessionName);
  const hasJoinedWhatsapp = useSessionStore((state) => state.hasJoinedWhatsapp);
  const setHasJoinedWhatsapp = useSessionStore((state) => state.setHasJoinedWhatsapp);
  const adminKey = useSessionStore((state) => state.adminKey);
  const setAdminKey = useSessionStore((state) => state.setAdminKey);
  const eventTokens = useSessionStore((state) => state.eventTokens);

  return useMemo(
    () => ({
      sessionName,
      setSessionName,
      isSessionSet: sessionName.trim().length > 0,
      hasJoinedWhatsapp,
      setHasJoinedWhatsapp,
      adminKey,
      setAdminKey,
      eventTokens
    }),
    [sessionName, setSessionName, hasJoinedWhatsapp, setHasJoinedWhatsapp, adminKey, setAdminKey, eventTokens]
  );
}
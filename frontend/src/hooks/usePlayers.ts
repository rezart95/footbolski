import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createPlayer,
  deletePlayer,
  listPlayerContactDetail,
  listPlayers,
  setPlayerPhone,
  updatePlayer,
  updatePlayerNotes
} from "../services/players.service";
import type { PlayerPayload } from "../types/player.types";

export function usePlayers() {
  return useQuery({ queryKey: ["players"], queryFn: listPlayers });
}

/** Admin-portal only: every player's phone number and scouting notes. Needs
 * the admin key on this device, so it stays disabled until one is entered; the
 * key is part of the query key so a new key refetches. */
export function usePlayerContactDetail(requestedBy: string, adminKey: string) {
  return useQuery({
    queryKey: ["players", "contact-detail", requestedBy, adminKey],
    queryFn: () => listPlayerContactDetail(requestedBy),
    enabled: requestedBy.trim().length > 0 && adminKey.length > 0,
    retry: false
  });
}

/** Admin-portal mutations: edit scouting notes, set a phone number, and
 * delete cards. The server requires the admin key and an admin name. */
export function useAdminPlayerActions() {
  const queryClient = useQueryClient();
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["players"] });

  return {
    setNotes: useMutation({
      mutationFn: ({ id, notes, requestedBy }: { id: string; notes: string | null; requestedBy: string }) =>
        updatePlayerNotes(id, notes, requestedBy),
      onSuccess: invalidate
    }),
    setPhone: useMutation({
      mutationFn: ({ id, phoneNumber, requestedBy }: { id: string; phoneNumber: string | null; requestedBy: string }) =>
        setPlayerPhone(id, phoneNumber, requestedBy),
      onSuccess: invalidate
    }),
    remove: useMutation({
      mutationFn: ({ id, requestedBy }: { id: string; requestedBy: string }) => deletePlayer(id, requestedBy),
      onSuccess: invalidate
    })
  };
}

export function usePlayerActions() {
  const queryClient = useQueryClient();
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["players"] });

  return {
    create: useMutation({
      mutationFn: ({ payload, requestedBy }: { payload: PlayerPayload; requestedBy: string }) =>
        createPlayer(payload, requestedBy),
      onSuccess: invalidate
    }),
    update: useMutation({
      mutationFn: ({ id, payload, requestedBy }: { id: string; payload: PlayerPayload; requestedBy: string }) =>
        updatePlayer(id, payload, requestedBy),
      onSuccess: invalidate
    })
  };
}

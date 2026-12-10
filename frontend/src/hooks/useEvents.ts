import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  cancelEvent,
  createEvent,
  deleteEvent,
  getEvent,
  getUpcomingEvent,
  listEvents,
  listVenues,
  setEventCost
} from "../services/events.service";
import { useSessionStore } from "../store/session.store";

export function useVenues() {
  return useQuery({ queryKey: ["venues"], queryFn: listVenues, retry: false });
}

export function useEvents() {
  return useQuery({ queryKey: ["events"], queryFn: listEvents, refetchInterval: 15_000 });
}

export function useUpcomingEvent() {
  return useQuery({ queryKey: ["events", "upcoming"], queryFn: getUpcomingEvent, refetchInterval: 15_000 });
}

export function useEvent(id: string) {
  return useQuery({ queryKey: ["events", id], queryFn: () => getEvent(id), refetchInterval: 15_000 });
}

export function useCreateEvent() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createEvent,
    onSuccess: (created) => {
      // The server keeps only a hash: this is the one chance to store the token.
      useSessionStore.getState().setEventToken(created.id, created.creator_token);
      return queryClient.invalidateQueries({ queryKey: ["events"] });
    }
  });
}

export function useCancelEvent(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (createdByName: string) => cancelEvent(id, createdByName),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["events"] })
  });
}

export function useSetEventCost(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ createdByName, totalCost }: { createdByName: string; totalCost: number }) =>
      setEventCost(id, createdByName, totalCost),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["events"] })
  });
}

export function useDeleteEvent(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (createdByName: string) => deleteEvent(id, createdByName),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["events"] })
  });
}

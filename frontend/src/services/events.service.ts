import { api } from "../lib/axios";
import type { EventCreated, EventPayload, EventSummary, Venue } from "../types/event.types";

export async function listVenues() {
  const { data } = await api.get<Venue[]>("/venues");
  return data;
}

export async function listEvents() {
  const { data } = await api.get<EventSummary[]>("/events");
  return data;
}

export async function getUpcomingEvent() {
  const { data } = await api.get<EventSummary | null>("/events/upcoming");
  return data;
}

export async function getEvent(id: string) {
  const { data } = await api.get<EventSummary>(`/events/${id}`);
  return data;
}

export async function createEvent(payload: EventPayload) {
  const { data } = await api.post<EventCreated>("/events", payload);
  return data;
}

export async function cancelEvent(id: string, created_by_name: string) {
  const { data } = await api.patch<EventSummary>(`/events/${id}/cancel`, { created_by_name });
  return data;
}

export async function setEventCost(id: string, created_by_name: string, total_cost: number) {
  const { data } = await api.patch<EventSummary>(`/events/${id}/cost`, { created_by_name, total_cost });
  return data;
}

export async function deleteEvent(id: string, created_by_name: string) {
  await api.delete(`/events/${id}`, { data: { created_by_name } });
}

import type {
  Profile,
  ProfileUpdate,
  ShoppingSettings,
  ShoppingSettingsUpdate,
} from "../types/profile";
import { request } from "./http";

export function getProfile(signal?: AbortSignal): Promise<Profile> {
  return request<Profile>("GET", "/profile", undefined, signal);
}

export function updateProfile(update: ProfileUpdate): Promise<Profile> {
  return request<Profile>("PATCH", "/profile", update);
}

export function getShoppingSettings(signal?: AbortSignal): Promise<ShoppingSettings> {
  return request<ShoppingSettings>("GET", "/profile/shopping-settings", undefined, signal);
}

export function updateShoppingSettings(update: ShoppingSettingsUpdate): Promise<ShoppingSettings> {
  return request<ShoppingSettings>("PATCH", "/profile/shopping-settings", update);
}

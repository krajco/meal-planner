export type PurchaseMode = "delivery" | "pickup" | "both";

export interface Profile {
  display_name: string;
  avatar_url: string | null;
  updated_at: string;
}

export interface ProfileUpdate {
  display_name?: string;
  avatar_url?: string | null;
}

export interface ShoppingSettings {
  street: string;
  city: string;
  district: string;
  postal_code: string | null;
  country_code: string;
  latitude: number | null;
  longitude: number | null;
  delivery_notes: string | null;
  purchase_mode: PurchaseMode;
  search_radius_km: number;
  preferred_stores: string[];
  excluded_stores: string[];
  max_stores: number;
  /** Desatinný reťazec (napr. "2.00"), nikdy number. */
  min_net_saving_for_extra_store: string;
  include_delivery_fee: boolean;
  include_minimum_order_cost: boolean;
  include_travel_cost: boolean;
  updated_at: string | null;
}

export type ShoppingSettingsUpdate = Partial<
  Omit<ShoppingSettings, "latitude" | "longitude" | "updated_at">
>;

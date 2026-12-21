import { message } from "./messages.js";
import { PLACE_COLORS } from "./place-pin.js";

// The server refuses longer names.
const MAX_NAME_LENGTH = 200;

export const CATEGORY_PINS = {
  emergency: { icon: "hospital", color: PLACE_COLORS.red },
  health_post: { icon: "hospital", color: PLACE_COLORS.teal },
  clinic: { icon: "doctor", color: PLACE_COLORS.purple },
  pharmacy: { icon: "pharmacy", color: PLACE_COLORS.green },
  supermarket: { icon: "grocery", color: PLACE_COLORS.pink },
  fuel_station: { icon: "fuel", color: PLACE_COLORS.gray },
  police: { icon: "police", color: PLACE_COLORS.blue },
  fire_station: { icon: "fire-station", color: PLACE_COLORS.orange },
  other: { icon: "marker", color: PLACE_COLORS.gray },
};

// Turns a search result into the same details that a place added by hand has.
export function createDetails(foundPlace) {
  const { category, name, address, phone, opening_hours: hours } = foundPlace;
  const notes = [
    address,
    phone && message("found.phone", { phone }),
    hours && message("found.hours", { hours }),
  ];
  return {
    name: (name ?? message(`category.one.${category}`)).slice(0, MAX_NAME_LENGTH),
    notes: notes.filter(Boolean).join("\n"),
    ...CATEGORY_PINS[category],
  };
}

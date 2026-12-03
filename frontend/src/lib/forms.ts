import type { FieldPath, FieldValues, UseFormSetError } from "react-hook-form";
import { ApiError } from "./api";

/**
 * Push server-side validation errors onto the matching form fields.
 * Returns a general message when the error isn't tied to a field (e.g. "slot is full").
 */
export function applyApiErrors<T extends FieldValues>(
  err: unknown,
  setError: UseFormSetError<T>,
  knownFields: string[],
): string | null {
  if (!(err instanceof ApiError)) return "Something went wrong. Please try again.";
  let unmatched = false;
  for (const fe of err.fieldErrors) {
    if (knownFields.includes(fe.field)) setError(fe.field as FieldPath<T>, { type: "server", message: fe.message });
    else unmatched = true;
  }
  const hasFieldErrors = err.fieldErrors.length > 0;
  return !hasFieldErrors || unmatched ? err.message : null;
}

export const PHONE_REGEX = /^\+?[0-9][0-9\s\-()]{6,24}$/;

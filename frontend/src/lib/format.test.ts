import { describe, expect, it } from "vitest";
import { ApiError } from "./api";
import { dayEndIso, dayStartIso, duration, money, statusLabel, toLocalInputValue } from "./format";

describe("format helpers", () => {
  it("formats durations", () => {
    expect(duration(45)).toBe("45 min");
    expect(duration(60)).toBe("1 h");
    expect(duration(90)).toBe("1 h 30 min");
  });

  it("formats money from API decimal strings", () => {
    expect(money("120.00")).toContain("120.00");
  });

  it("humanises statuses", () => {
    expect(statusLabel("IN_PROGRESS")).toBe("In progress");
    expect(statusLabel("PENDING")).toBe("Pending");
  });

  it("produces a datetime-local value in local time", () => {
    expect(toLocalInputValue(new Date(2026, 11, 5, 9, 5))).toBe("2026-12-05T09:05");
  });

  it("day range covers the whole local day", () => {
    const start = new Date(dayStartIso("2026-12-05")).getTime();
    const end = new Date(dayEndIso("2026-12-05")).getTime();
    expect(end - start).toBeGreaterThan(23 * 3600_000);
    expect(end - start).toBeLessThan(25 * 3600_000 + 1000); // DST days are 23-25h
  });
});

describe("ApiError", () => {
  it("exposes field errors only when details is a list", () => {
    const withFields = new ApiError(422, "validation_error", "bad", [{ field: "email", message: "invalid" }]);
    expect(withFields.fieldErrors).toEqual([{ field: "email", message: "invalid" }]);
    const withObject = new ApiError(409, "invalid_status_transition", "no", { allowed: ["CONFIRMED"] });
    expect(withObject.fieldErrors).toEqual([]);
  });
});

import {describe, expect, it} from "vitest";
import {ApiError, apiUrl, clean, toApiError} from "../lib/api/client";

describe("apiUrl", () => {
  it("normalizes slashes", () => expect(apiUrl("http://localhost:8000/", "/health")).toBe("http://localhost:8000/health"));
});

describe("toApiError", () => {
  it("reads the error envelope", () => {
    const e = toApiError(422, {error: {code: "SHIPMENT_NOT_VALIDATED", message: "Needs confirmation", details: [{a: 1}]}});
    expect(e).toBeInstanceOf(ApiError);
    expect([e.status, e.code, e.message, e.details]).toEqual([422, "SHIPMENT_NOT_VALIDATED", "Needs confirmation", [{a: 1}]]);
  });
  it("maps network failures", () => expect(toApiError(0, null).code).toBe("API_UNREACHABLE"));
  it("maps bare validation errors", () => expect(toApiError(422, {detail: []}).code).toBe("VALIDATION_ERROR"));
  it("maps other statuses", () => expect(toApiError(500, "x").code).toBe("HTTP_500"));
});

describe("clean", () => {
  it("drops empty, null, NaN and empty lists but keeps zero-free values", () => {
    expect(clean({cargo_category: "SERVER", quantity: null, total_weight_kg: Number.NaN, time_window_text: "",
      required_capabilities: [], preferred_capabilities: ["CRATING"]}))
      .toEqual({cargo_category: "SERVER", preferred_capabilities: ["CRATING"]});
  });
});

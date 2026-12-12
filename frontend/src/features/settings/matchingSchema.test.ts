import { describe, expect, it } from "vitest";

import { DEFAULT_WEIGHTS, weightsSchema } from "./matchingSchema";

describe("weightsSchema", () => {
  it("accepts weights that add up to 100", () => {
    expect(weightsSchema.safeParse(DEFAULT_WEIGHTS).success).toBe(true);
  });

  it("rejects other totals and negative values", () => {
    expect(weightsSchema.safeParse({ ...DEFAULT_WEIGHTS, technical: 40 }).success).toBe(false);
    expect(weightsSchema.safeParse({ ...DEFAULT_WEIGHTS, technical: -5, experience: 65 }).success).toBe(false);
  });
});

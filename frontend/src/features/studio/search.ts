import { z } from "zod";

/** URL search params for the Application Studio. Invalid values are dropped. */
export const studioSearchSchema = z.object({
  jobId: z.coerce.number().int().min(1).optional().catch(undefined),
  doc: z.coerce.number().int().min(1).optional().catch(undefined),
  type: z.enum(["cv", "cover_letter", "answers"]).optional().catch(undefined),
});

export type StudioSearch = z.infer<typeof studioSearchSchema>;

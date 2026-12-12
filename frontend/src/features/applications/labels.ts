import type { ApplicationEventType, ApplicationStatus, ReminderKind } from "@/types/api";

export const STATUSES: ApplicationStatus[] = [
  "interested",
  "preparing",
  "applied",
  "recruiter_screening",
  "technical_interview",
  "final_interview",
  "offer",
  "rejected",
  "withdrawn",
];

export const STATUS_LABELS: Record<ApplicationStatus, string> = {
  interested: "Interested",
  preparing: "Preparing",
  applied: "Applied",
  recruiter_screening: "Recruiter screening",
  technical_interview: "Technical interview",
  final_interview: "Final interview",
  offer: "Offer",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

export const STATUS_TONES: Record<ApplicationStatus, "neutral" | "accent" | "success" | "warning" | "danger"> = {
  interested: "neutral",
  preparing: "neutral",
  applied: "accent",
  recruiter_screening: "accent",
  technical_interview: "warning",
  final_interview: "warning",
  offer: "success",
  rejected: "danger",
  withdrawn: "neutral",
};

export const EVENT_LABELS: Record<ApplicationEventType, string> = {
  job_saved: "Job saved",
  application_started: "Application started",
  documents_generated: "Documents generated",
  documents_linked: "Documents linked",
  application_submitted: "Application submitted",
  recruiter_contacted: "Recruiter contacted",
  interview_scheduled: "Interview scheduled",
  interview_completed: "Interview completed",
  offer_received: "Offer received",
  rejection_received: "Rejection received",
  withdrawn: "Withdrawn",
  status_changed: "Status changed",
  followed_up: "Followed up",
  note: "Note",
};

/** Events you can add yourself (the others are recorded automatically). */
export const MANUAL_EVENTS: ApplicationEventType[] = [
  "note",
  "recruiter_contacted",
  "interview_completed",
  "followed_up",
  "application_submitted",
  "offer_received",
  "rejection_received",
];

export const REMINDER_LABELS: Record<ReminderKind, string> = {
  follow_up: "Follow-up",
  interview: "Interview",
  review: "Review",
  custom: "Reminder",
};

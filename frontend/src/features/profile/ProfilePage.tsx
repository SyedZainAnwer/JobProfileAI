import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { useFieldArray, useForm, type FieldPath, type UseFormReturn } from "react-hook-form";

import { PageHeader } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { ErrorState, Skeleton } from "@/components/ui/States";
import { MatchingStatusBanner } from "@/features/jobs/components/MatchingStatusBanner";
import {
  DEGREE_LEVEL_LABELS,
  EDUCATION_STATUS_LABELS,
  EMPLOYMENT_LABELS,
  LANGUAGE_LEVEL_LABELS,
  SKILL_LEVEL_LABELS,
  WORK_MODE_LABELS,
} from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { LanguageLevel, Profile } from "@/types/api";

import { CvCard } from "./components/CvCard";
import {
  EMPTY_EDUCATION,
  EMPTY_EXPERIENCE,
  EMPTY_PROJECT,
  fromFormValues,
  profileFormSchema,
  toFormValues,
  type ProfileFormValues,
} from "./profileSchema";
import { useProfile, useSaveProfile } from "./queries";

type Form = UseFormReturn<ProfileFormValues>;

const WORK_MODES = ["remote", "hybrid", "onsite"] as const;
const EMPLOYMENT_TYPES = ["full_time", "part_time", "working_student", "internship", "contract", "apprenticeship"] as const;
const LANGUAGE_LEVELS = Object.keys(LANGUAGE_LEVEL_LABELS) as LanguageLevel[];

function errorAt(form: Form, path: string): string | undefined {
  const parts = path.split(".");
  let node: unknown = form.formState.errors;
  for (const part of parts) node = (node as Record<string, unknown> | undefined)?.[part];
  return (node as { message?: string } | undefined)?.message;
}

function TextField({
  form,
  name,
  label,
  hint,
  className,
  ...props
}: {
  form: Form;
  name: FieldPath<ProfileFormValues>;
  label: string;
  hint?: ReactNode;
  className?: string;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "form" | "name">) {
  return (
    <Field label={label} hint={hint} error={errorAt(form, name)} className={className}>
      {(aria) => <Input {...aria} {...props} {...form.register(name)} />}
    </Field>
  );
}

function AreaField({
  form,
  name,
  label,
  hint,
  rows = 3,
  className,
}: {
  form: Form;
  name: FieldPath<ProfileFormValues>;
  label: string;
  hint?: ReactNode;
  rows?: number;
  className?: string;
}) {
  return (
    <Field label={label} hint={hint} error={errorAt(form, name)} className={className}>
      {(aria) => <Textarea {...aria} rows={rows} {...form.register(name)} />}
    </Field>
  );
}

function ItemActions({
  index,
  count,
  label,
  onMove,
  onRemove,
}: {
  index: number;
  count: number;
  label: string;
  onMove: (from: number, to: number) => void;
  onRemove: (index: number) => void;
}) {
  return (
    <div className="flex items-center gap-1">
      <Button variant="ghost" size="sm" aria-label={`Move ${label} up`} disabled={index === 0} onClick={() => onMove(index, index - 1)}>
        <ArrowUp aria-hidden className="size-4" />
      </Button>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Move ${label} down`}
        disabled={index === count - 1}
        onClick={() => onMove(index, index + 1)}
      >
        <ArrowDown aria-hidden className="size-4" />
      </Button>
      <Button variant="ghost" size="sm" aria-label={`Remove ${label}`} onClick={() => onRemove(index)}>
        <Trash2 aria-hidden className="size-4" />
      </Button>
    </div>
  );
}

function BasicsSection({ form }: { form: Form }) {
  return (
    <Card>
      <CardHeader title="About you" />
      <div className="grid gap-4 px-5 py-5 md:grid-cols-2">
        <TextField form={form} name="full_name" label="Full name" autoComplete="name" />
        <TextField form={form} name="headline" label="Headline" placeholder="e.g. Full Stack Software Engineer" />
        <TextField form={form} name="location" label="Where you live" placeholder="City, country" />
        <TextField form={form} name="available_from" label="Available from" type="date" />
        <TextField form={form} name="email" label="E-mail" type="email" autoComplete="email" hint="Shown on generated CVs and letters." />
        <TextField form={form} name="phone" label="Phone" type="tel" autoComplete="tel" hint="Optional." />
        <AreaField
          form={form}
          name="links"
          label="Links"
          rows={2}
          className="md:col-span-2"
          hint="One per line, e.g. portfolio, GitHub, LinkedIn. Shown in the CV header."
        />
        <AreaField
          form={form}
          name="summary"
          label="Summary"
          className="md:col-span-2"
          hint="Optional. Only facts you want applications to use."
        />
      </div>
    </Card>
  );
}

function PreferencesSection({ form }: { form: Form }) {
  return (
    <Card>
      <CardHeader title="Job preferences" description="Used to rank jobs. Comma separated lists." />
      <div className="grid gap-4 px-5 py-5 md:grid-cols-2">
        <AreaField form={form} name="target_titles" label="Target roles" rows={2} className="md:col-span-2" />
        <AreaField form={form} name="preferred_locations" label="Preferred cities" rows={2} />
        <TextField form={form} name="preferred_countries" label="Countries" hint="Two-letter codes, e.g. DE, AT" />
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-fg">Work modes</legend>
          <div className="flex flex-wrap gap-4">
            {WORK_MODES.map((mode) => (
              <label key={mode} className="flex items-center gap-2 text-sm text-fg">
                <input type="checkbox" value={mode} className="size-4 accent-[var(--accent)]" {...form.register("work_modes")} />
                {WORK_MODE_LABELS[mode]}
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-fg">Job types</legend>
          <div className="flex flex-wrap gap-x-4 gap-y-2">
            {EMPLOYMENT_TYPES.map((type) => (
              <label key={type} className="flex items-center gap-2 text-sm text-fg">
                <input
                  type="checkbox"
                  value={type}
                  className="size-4 accent-[var(--accent)]"
                  {...form.register("employment_types")}
                />
                {EMPLOYMENT_LABELS[type]}
              </label>
            ))}
          </div>
        </fieldset>
        <Field label="Open to relocating?" error={errorAt(form, "willing_to_relocate")}>
          {(aria) => (
            <Select {...aria} {...form.register("willing_to_relocate")}>
              <option value="">Not specified</option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
            </Select>
          )}
        </Field>
        <div className="grid grid-cols-[1fr_6rem] gap-2">
          <TextField
            form={form}
            name="salary_min"
            label="Minimum salary (yearly, gross)"
            inputMode="numeric"
            hint="Leave empty if you don't want salary to count."
          />
          <TextField form={form} name="salary_currency" label="Currency" maxLength={3} />
        </div>
        <AreaField form={form} name="preferred_technologies" label="Preferred technologies" rows={2} />
        <AreaField form={form} name="excluded_technologies" label="Excluded technologies" rows={2} />
        <AreaField form={form} name="excluded_companies" label="Excluded companies" rows={2} />
        <AreaField
          form={form}
          name="excluded_keywords"
          label="Excluded keywords / industries"
          rows={2}
          hint="Jobs mentioning these get low priority, e.g. defence, gambling."
        />
        <AreaField
          form={form}
          name="work_authorization"
          label="Work authorisation (optional)"
          rows={2}
          className="md:col-span-2"
          hint="Only if you want to provide it."
        />
      </div>
    </Card>
  );
}

function SkillsSection({ form }: { form: Form }) {
  const skills = useFieldArray({ control: form.control, name: "skills" });
  return (
    <Card>
      <CardHeader
        title="Skills"
        description="Leave the level empty if you prefer not to rate it. Technologies on experience and projects count too."
        actions={
          <Button size="sm" variant="secondary" onClick={() => skills.append({ name: "", level: "", category: "" })}>
            <Plus aria-hidden className="size-4" /> Add skill
          </Button>
        }
      />
      <div className="grid gap-2 px-5 py-4 sm:grid-cols-2 xl:grid-cols-3">
        {skills.fields.length === 0 && <p className="text-sm text-muted">No skills yet.</p>}
        {skills.fields.map((field, index) => (
          <div key={field.id} className="flex items-start gap-1.5">
            <div className="min-w-0 flex-1">
              <Input
                aria-label={`Skill ${index + 1}`}
                aria-invalid={errorAt(form, `skills.${index}.name`) ? true : undefined}
                {...form.register(`skills.${index}.name`)}
              />
              {errorAt(form, `skills.${index}.name`) && (
                <p className="mt-1 text-xs text-danger">{errorAt(form, `skills.${index}.name`)}</p>
              )}
            </div>
            <Select aria-label={`Level of skill ${index + 1}`} className="w-32" {...form.register(`skills.${index}.level`)}>
              <option value="">No level</option>
              {Object.entries(SKILL_LEVEL_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
            <Button variant="ghost" size="sm" className="h-10" aria-label={`Remove skill ${index + 1}`} onClick={() => skills.remove(index)}>
              <Trash2 aria-hidden className="size-4" />
            </Button>
          </div>
        ))}
      </div>
    </Card>
  );
}

function ExperienceSection({ form }: { form: Form }) {
  const items = useFieldArray({ control: form.control, name: "experiences" });
  return (
    <Card>
      <CardHeader
        title="Work experience"
        description="Student and part-time roles count half towards years of experience."
        actions={
          <Button size="sm" variant="secondary" onClick={() => items.append({ ...EMPTY_EXPERIENCE })}>
            <Plus aria-hidden className="size-4" /> Add experience
          </Button>
        }
      />
      <div className="divide-y divide-line">
        {items.fields.length === 0 && <p className="px-5 py-4 text-sm text-muted">No experience yet.</p>}
        {items.fields.map((field, index) => {
          const current = form.watch(`experiences.${index}.is_current`);
          return (
            <fieldset key={field.id} className="grid gap-4 px-5 py-5 md:grid-cols-2">
              <legend className="sr-only">Experience {index + 1}</legend>
              <div className="flex items-center justify-between md:col-span-2">
                <p className="text-sm font-medium text-fg">
                  {form.watch(`experiences.${index}.title`) || "New role"}
                  {form.watch(`experiences.${index}.company`) && ` · ${form.watch(`experiences.${index}.company`)}`}
                </p>
                <ItemActions index={index} count={items.fields.length} label={`experience ${index + 1}`} onMove={items.move} onRemove={items.remove} />
              </div>
              <TextField form={form} name={`experiences.${index}.title`} label="Job title" />
              <TextField form={form} name={`experiences.${index}.company`} label="Company" />
              <TextField form={form} name={`experiences.${index}.location`} label="Location" />
              <Field label="Employment type" error={errorAt(form, `experiences.${index}.employment_type`)}>
                {(aria) => (
                  <Select {...aria} {...form.register(`experiences.${index}.employment_type`)}>
                    <option value="">Not specified</option>
                    {EMPLOYMENT_TYPES.map((type) => (
                      <option key={type} value={type}>
                        {EMPLOYMENT_LABELS[type]}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <TextField form={form} name={`experiences.${index}.start`} label="Start" type="month" />
              <div className="space-y-2">
                <TextField form={form} name={`experiences.${index}.end`} label="End" type="month" disabled={current} />
                <label className="flex items-center gap-2 text-sm text-fg">
                  <input type="checkbox" className="size-4 accent-[var(--accent)]" {...form.register(`experiences.${index}.is_current`)} />
                  I currently work here
                </label>
              </div>
              <AreaField
                form={form}
                name={`experiences.${index}.highlights`}
                label="What you did"
                rows={5}
                className="md:col-span-2"
                hint="One point per line. Only real, verifiable facts."
              />
              <TextField
                form={form}
                name={`experiences.${index}.technologies`}
                label="Technologies"
                className="md:col-span-2"
                hint="Comma separated."
              />
            </fieldset>
          );
        })}
      </div>
    </Card>
  );
}

function EducationSection({ form }: { form: Form }) {
  const items = useFieldArray({ control: form.control, name: "education" });
  return (
    <Card>
      <CardHeader
        title="Education"
        actions={
          <Button size="sm" variant="secondary" onClick={() => items.append({ ...EMPTY_EDUCATION })}>
            <Plus aria-hidden className="size-4" /> Add education
          </Button>
        }
      />
      <div className="divide-y divide-line">
        {items.fields.length === 0 && <p className="px-5 py-4 text-sm text-muted">No education yet.</p>}
        {items.fields.map((field, index) => (
          <fieldset key={field.id} className="grid gap-4 px-5 py-5 md:grid-cols-2">
            <legend className="sr-only">Education {index + 1}</legend>
            <div className="flex items-center justify-between md:col-span-2">
              <p className="text-sm font-medium text-fg">{form.watch(`education.${index}.degree`) || "New entry"}</p>
              <ItemActions index={index} count={items.fields.length} label={`education ${index + 1}`} onMove={items.move} onRemove={items.remove} />
            </div>
            <TextField form={form} name={`education.${index}.degree`} label="Degree" />
            <TextField form={form} name={`education.${index}.institution`} label="Institution" />
            <Field label="Degree level">
              {(aria) => (
                <Select {...aria} {...form.register(`education.${index}.degree_level`)}>
                  <option value="">Not specified</option>
                  {Object.entries(DEGREE_LEVEL_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label="Status" hint="“In progress” + end date = expected graduation.">
              {(aria) => (
                <Select {...aria} {...form.register(`education.${index}.status`)}>
                  {Object.entries(EDUCATION_STATUS_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <TextField form={form} name={`education.${index}.field_of_study`} label="Field of study" />
            <TextField form={form} name={`education.${index}.location`} label="Location" />
            <TextField form={form} name={`education.${index}.start`} label="Start" type="month" />
            <TextField form={form} name={`education.${index}.end`} label="End / expected end" type="month" />
            <TextField form={form} name={`education.${index}.grade`} label="Grade (optional)" />
            <AreaField form={form} name={`education.${index}.highlights`} label="Highlights (optional)" rows={2} hint="One per line." />
          </fieldset>
        ))}
      </div>
    </Card>
  );
}

function ProjectsSection({ form }: { form: Form }) {
  const items = useFieldArray({ control: form.control, name: "projects" });
  return (
    <Card>
      <CardHeader
        title="Projects"
        actions={
          <Button size="sm" variant="secondary" onClick={() => items.append({ ...EMPTY_PROJECT })}>
            <Plus aria-hidden className="size-4" /> Add project
          </Button>
        }
      />
      <div className="divide-y divide-line">
        {items.fields.length === 0 && <p className="px-5 py-4 text-sm text-muted">No projects yet.</p>}
        {items.fields.map((field, index) => (
          <fieldset key={field.id} className="grid gap-4 px-5 py-5 md:grid-cols-2">
            <legend className="sr-only">Project {index + 1}</legend>
            <div className="flex items-center justify-between md:col-span-2">
              <p className="text-sm font-medium text-fg">{form.watch(`projects.${index}.name`) || "New project"}</p>
              <ItemActions index={index} count={items.fields.length} label={`project ${index + 1}`} onMove={items.move} onRemove={items.remove} />
            </div>
            <TextField form={form} name={`projects.${index}.name`} label="Name" />
            <TextField form={form} name={`projects.${index}.role`} label="Your role" />
            <TextField form={form} name={`projects.${index}.url`} label="Link" type="url" placeholder="https://" />
            <TextField form={form} name={`projects.${index}.technologies`} label="Technologies" hint="Comma separated." />
            <AreaField form={form} name={`projects.${index}.description`} label="Description" rows={2} className="md:col-span-2" />
            <AreaField
              form={form}
              name={`projects.${index}.highlights`}
              label="Highlights"
              rows={2}
              className="md:col-span-2"
              hint="One per line."
            />
          </fieldset>
        ))}
      </div>
    </Card>
  );
}

function LanguagesSection({ form }: { form: Form }) {
  const items = useFieldArray({ control: form.control, name: "languages" });
  return (
    <Card>
      <CardHeader
        title="Languages"
        description="CEFR levels. German requirements are compared against this."
        actions={
          <Button size="sm" variant="secondary" onClick={() => items.append({ language: "", level: "b1" })}>
            <Plus aria-hidden className="size-4" /> Add language
          </Button>
        }
      />
      <div className="grid gap-2 px-5 py-4 sm:grid-cols-2">
        {items.fields.length === 0 && <p className="text-sm text-muted">No languages yet.</p>}
        {items.fields.map((field, index) => (
          <div key={field.id} className="flex items-start gap-1.5">
            <div className="min-w-0 flex-1">
              <Input
                aria-label={`Language ${index + 1}`}
                placeholder="e.g. German"
                aria-invalid={errorAt(form, `languages.${index}.language`) ? true : undefined}
                {...form.register(`languages.${index}.language`)}
              />
              {errorAt(form, `languages.${index}.language`) && (
                <p className="mt-1 text-xs text-danger">{errorAt(form, `languages.${index}.language`)}</p>
              )}
            </div>
            <Select aria-label={`Level of language ${index + 1}`} className="w-28" {...form.register(`languages.${index}.level`)}>
              {LANGUAGE_LEVELS.map((level) => (
                <option key={level} value={level}>
                  {LANGUAGE_LEVEL_LABELS[level]}
                </option>
              ))}
            </Select>
            <Button variant="ghost" size="sm" className="h-10" aria-label={`Remove language ${index + 1}`} onClick={() => items.remove(index)}>
              <Trash2 aria-hidden className="size-4" />
            </Button>
          </div>
        ))}
      </div>
    </Card>
  );
}

export function ProfileForm({ profile }: { profile: Profile | null }) {
  const save = useSaveProfile();
  const form = useForm<ProfileFormValues>({
    resolver: zodResolver(profileFormSchema),
    defaultValues: toFormValues(profile),
  });
  const { isDirty, isSubmitted, isValid } = form.formState;

  useEffect(() => form.reset(toFormValues(profile)), [profile, form]);

  const addSkill = (name: string) => {
    const existing = form.getValues("skills").map((s) => s.name.trim().toLowerCase());
    if (existing.includes(name.toLowerCase())) return false;
    form.setValue("skills", [...form.getValues("skills"), { name, level: "", category: "" }], { shouldDirty: true });
    return true;
  };
  const addLanguage = (language: string) => {
    const existing = form.getValues("languages").map((l) => l.language.trim().toLowerCase());
    if (existing.includes(language.toLowerCase())) return false;
    form.setValue("languages", [...form.getValues("languages"), { language, level: "b1" }], { shouldDirty: true });
    return true;
  };

  return (
    <form noValidate onSubmit={form.handleSubmit((values) => save.mutate(fromFormValues(values)))} className="space-y-5 pb-24">
      <BasicsSection form={form} />
      <PreferencesSection form={form} />
      <SkillsSection form={form} />
      <ExperienceSection form={form} />
      <EducationSection form={form} />
      <ProjectsSection form={form} />
      <LanguagesSection form={form} />
      <CvCard profileExists={profile !== null} onAddSkill={addSkill} onAddLanguage={addLanguage} />

      <div className="sticky bottom-0 z-10 -mx-1 flex flex-wrap items-center justify-end gap-3 rounded-xl border border-line bg-panel/95 px-4 py-3 shadow-sm backdrop-blur">
        <p aria-live="polite" className="mr-auto text-sm">
          {save.isError ? (
            <span className="text-danger">{errorMessage(save.error)}</span>
          ) : isSubmitted && !isValid ? (
            <span className="text-danger">Please fix the highlighted fields.</span>
          ) : save.isSuccess && !isDirty ? (
            <span className="text-success">Saved. Scores are being updated.</span>
          ) : isDirty ? (
            <span className="text-muted">Unsaved changes</span>
          ) : null}
        </p>
        {isDirty && (
          <Button variant="ghost" onClick={() => form.reset(toFormValues(profile))}>
            Discard
          </Button>
        )}
        <Button type="submit" loading={save.isPending} disabled={!isDirty && profile !== null}>
          {profile ? "Save profile" : "Create profile"}
        </Button>
      </div>
    </form>
  );
}

export function ProfilePage() {
  const profile = useProfile();
  return (
    <>
      <PageHeader
        title="My profile"
        description="The single source of truth for matching and, later, your applications. Only add facts you can back up."
      />
      <div className="space-y-5">
        <MatchingStatusBanner />
        {profile.isPending ? (
          <div className="space-y-4">
            <Skeleton className="h-40 w-full" />
            <Skeleton className="h-64 w-full" />
          </div>
        ) : profile.isError ? (
          <Card>
            <ErrorState error={profile.error} onRetry={() => profile.refetch()} />
          </Card>
        ) : (
          <>
            {profile.data === null && (
              <p className="rounded-lg bg-subtle px-3 py-2 text-sm text-muted">
                No profile yet. Fill in the form, or import a JSON file with{" "}
                <code className="font-mono">flask profile import data/profile_seed.json</code>.
              </p>
            )}
            <ProfileForm profile={profile.data} />
          </>
        )}
      </div>
    </>
  );
}

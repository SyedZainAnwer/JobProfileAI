import { Search, X } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Field";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { EMPLOYMENT_LABELS, RECOMMENDATION_LABELS, SENIORITY_LABELS, WORK_MODE_LABELS } from "@/lib/format";
import type { JobFacets } from "@/types/api";

import { DEFAULT_SORT, hasActiveFilters, type JobSearch } from "../search";

interface JobFiltersProps {
  search: JobSearch;
  facets?: JobFacets;
  onChange: (patch: Partial<JobSearch>) => void;
  onReset: () => void;
}

const WORK_MODES = ["remote", "hybrid", "onsite"] as const;
const EMPLOYMENT_TYPES = ["full_time", "part_time", "working_student", "internship", "contract"] as const;
const SENIORITIES = ["junior", "intern", "mid", "senior", "lead"] as const;
const RECOMMENDATIONS = ["strong", "good", "possible", "low"] as const;

export function JobFilters({ search, facets, onChange, onReset }: JobFiltersProps) {
  const [query, setQuery] = useState(search.q ?? "");
  const debouncedQuery = useDebouncedValue(query, 300);

  useEffect(() => {
    if ((debouncedQuery || undefined) !== search.q) onChange({ q: debouncedQuery || undefined });
  }, [debouncedQuery]);

  useEffect(() => {
    setQuery(search.q ?? "");
  }, [search.q]);

  const select = (key: keyof JobSearch) => (event: React.ChangeEvent<HTMLSelectElement>) =>
    onChange({ [key]: event.target.value || undefined });

  return (
    <div className="space-y-3">
      <div className="relative">
        <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
        <Input
          type="search"
          aria-label="Search jobs"
          placeholder="Search title, company or description…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          className="pl-9"
        />
      </div>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <Select aria-label="Match" value={search.recommendation ?? ""} onChange={select("recommendation")}>
          <option value="">Any match</option>
          {RECOMMENDATIONS.map((rec) => (
            <option key={rec} value={rec}>
              {RECOMMENDATION_LABELS[rec]}
            </option>
          ))}
        </Select>
        <Select aria-label="Technology" value={search.skill ?? ""} onChange={select("skill")}>
          <option value="">Any technology</option>
          {search.skill && !facets?.skills.some((s) => s.value === search.skill) && (
            <option value={search.skill}>{search.skill}</option>
          )}
          {facets?.skills.map((s) => (
            <option key={s.value} value={s.value}>
              {s.value} ({s.count})
            </option>
          ))}
        </Select>
        <Select aria-label="City" value={search.city ?? ""} onChange={select("city")}>
          <option value="">All locations</option>
          {facets?.cities.map((c) => (
            <option key={c.value} value={c.value}>
              {c.value} ({c.count})
            </option>
          ))}
        </Select>
        <Select aria-label="Work mode" value={search.work_mode ?? ""} onChange={select("work_mode")}>
          <option value="">Any work mode</option>
          {WORK_MODES.map((mode) => (
            <option key={mode} value={mode}>
              {WORK_MODE_LABELS[mode]}
            </option>
          ))}
        </Select>
        <Select aria-label="Job type" value={search.employment_type ?? ""} onChange={select("employment_type")}>
          <option value="">Any job type</option>
          {EMPLOYMENT_TYPES.map((type) => (
            <option key={type} value={type}>
              {EMPLOYMENT_LABELS[type]}
            </option>
          ))}
        </Select>
        <Select aria-label="Seniority" value={search.seniority ?? ""} onChange={select("seniority")}>
          <option value="">Any level</option>
          {SENIORITIES.map((level) => (
            <option key={level} value={level}>
              {SENIORITY_LABELS[level]}
            </option>
          ))}
        </Select>
        <Select aria-label="Listing language" value={search.language ?? ""} onChange={select("language")}>
          <option value="">Any language</option>
          <option value="en">English listing</option>
          <option value="de">German listing</option>
        </Select>
        <Select aria-label="Source" value={search.source ?? ""} onChange={select("source")}>
          <option value="">All sources</option>
          {facets?.sources.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label ?? s.value} ({s.count})
            </option>
          ))}
        </Select>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-muted">
          Sort by
          <Select
            className="h-8 w-auto"
            value={search.sort ?? DEFAULT_SORT}
            onChange={(event) =>
              onChange({ sort: event.target.value === DEFAULT_SORT ? undefined : (event.target.value as JobSearch["sort"]) })
            }
          >
            <option value="score">Best match</option>
            <option value="published_at">Newest published</option>
            <option value="salary">Highest salary</option>
            <option value="first_seen_at">Recently discovered</option>
            <option value="company">Company (A–Z)</option>
            <option value="title">Title (A–Z)</option>
          </Select>
        </label>
        <label className="flex items-center gap-2 text-sm text-muted">
          <input
            type="checkbox"
            className="size-4 accent-[var(--accent)]"
            checked={search.graduate_friendly === true}
            onChange={(event) => onChange({ graduate_friendly: event.target.checked || undefined })}
          />
          Graduate-friendly only
        </label>
        </div>
        {hasActiveFilters(search) && (
          <Button variant="ghost" size="sm" onClick={onReset}>
            <X aria-hidden className="size-4" />
            Clear filters
          </Button>
        )}
      </div>
    </div>
  );
}

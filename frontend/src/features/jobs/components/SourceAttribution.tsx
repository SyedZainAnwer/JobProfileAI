/** Arbeitnow's API terms (arbeitnow.com/terms §11) require a link back to Arbeitnow.com. */
export function SourceAttribution() {
  return (
    <p className="pt-2 text-center text-xs text-muted">
      Job data from{" "}
      <a href="https://www.arbeitnow.com" target="_blank" rel="noopener noreferrer" className="underline hover:text-fg">
        Arbeitnow.com
      </a>{" "}
      and public Greenhouse job boards. Listings belong to the respective employers.
    </p>
  );
}

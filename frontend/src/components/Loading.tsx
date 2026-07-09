export function Loading({ label = "Loading" }: { label?: string }) {
  return <span className="loading">{label}...</span>;
}


export default function Loader({ label = "Loading..." }) {
  return (
    <div className="loader-screen" role="status" aria-live="polite">
      <div className="spinner" />
      <span>{label}</span>
    </div>
  );
}


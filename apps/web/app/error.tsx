"use client";

export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-6 text-white">
      <div className="max-w-md rounded-2xl border border-red-500/30 bg-red-950/20 p-6 text-center">
        <h2 className="text-xl font-bold text-red-400">Application Error</h2>
        <p className="mt-2 text-xs text-slate-300">{error.message || "An unexpected error occurred."}</p>
        <button
          onClick={() => reset()}
          className="mt-4 rounded-xl bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-500"
        >
          Try Again
        </button>
      </div>
    </div>
  );
}

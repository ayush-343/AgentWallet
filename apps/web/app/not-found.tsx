export default function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 text-white">
      <div className="text-center">
        <h2 className="text-2xl font-bold">404 - Page Not Found</h2>
        <a href="/" className="mt-4 inline-block text-blue-400 underline">
          Return Home
        </a>
      </div>
    </div>
  );
}

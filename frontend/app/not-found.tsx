export default function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <p className="mb-3 text-5xl font-bold text-slate-900">404</p>

        <h1 className="mb-3 text-2xl font-bold text-slate-900">
          Page not found
        </h1>

        <p className="mb-6 text-sm leading-6 text-slate-600">
          The page you are looking for doesn't exist or may have been moved.
        </p>

        <a
          href="/"
          className="inline-block rounded-lg bg-blue-600 px-5 py-2.5 font-medium text-white transition hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          Go to dashboard
        </a>
      </div>
    </div>
  );
}

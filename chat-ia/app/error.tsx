"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6">
      <h1 className="text-2xl font-semibold">Algo salió mal</h1>
      <p className="mt-3 text-sm text-zinc-500">Puedes intentar de nuevo.</p>
      <button onClick={reset} className="mt-6 w-fit rounded-xl bg-indigo-600 px-4 py-2 text-white">Reintentar</button>
    </main>
  );
}

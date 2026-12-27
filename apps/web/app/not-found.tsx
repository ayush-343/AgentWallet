import Link from "next/link";

export default function NotFound() {
  return (
    <main className="min-h-dvh grid place-items-center p-6 text-center">
      <div>
        <h1 className="text-2xl font-bold tracking-display">There is no page here</h1>
        <Link href="/" className="mt-3 inline-block font-semibold text-blue underline underline-offset-4 hover:text-blue-dark">
          Go to AgentWallet
        </Link>
      </div>
    </main>
  );
}

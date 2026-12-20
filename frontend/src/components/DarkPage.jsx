/** Page shell with the same dark plum background as the landing hero; content cards stay white. */
export default function DarkPage({ children }) {
  return (
    <div className="relative hero-dark min-h-[calc(100vh-4rem)] text-white">
      <div className="absolute inset-0 dots-light pointer-events-none" />
      <div className="relative">{children}</div>
    </div>
  );
}

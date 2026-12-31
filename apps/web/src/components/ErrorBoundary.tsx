import { Component, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { hasError: boolean };

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <main className="mx-auto max-w-xl p-8">
          <h1 className="text-2xl font-bold">Something went wrong</h1>
          <p className="mt-3 text-[var(--color-text-secondary)]">
            Reload the page to continue. No document or financial details are shown here.
          </p>
          <button
            type="button"
            className="mt-6 rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 font-semibold text-white"
            onClick={() => this.setState({ hasError: false })}
          >
            Try again
          </button>
        </main>
      );
    }
    return this.props.children;
  }
}

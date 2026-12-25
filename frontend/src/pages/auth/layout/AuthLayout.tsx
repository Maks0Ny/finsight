import type { ReactNode } from "react";
import { AuthHeader } from "../components/AuthHeader";
import { AuthFooter } from "../components/AuthFooter";
import { AuthIllustration } from "../components/AuthIllustration";

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth-page">
      <AuthHeader />
      <main className="auth-main">
        <div className="auth-intro">
          <h2>Финансы компании<br /><span>в одном окне</span></h2>
          <p>Загружайте CSV и XML, находите нужные операции и собирайте отчёты по расходам и поступлениям.</p>
          <AuthIllustration />
        </div>
        {children}
      </main>
      <AuthFooter />
    </div>
  );
}

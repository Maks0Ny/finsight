import { AppRouter } from "./AppRouter";
import { ThemeProvider } from "../features/profile/theme/ThemeSwitcher";

export function App() {
  return (
    <ThemeProvider>
      <AppRouter />
    </ThemeProvider>
  );
}

import type { IconName } from "../../../../shared/ui/Icon/Icon";

export type SidebarNavigationItem = {
  label: string;
  path: string;
  icon: IconName;
};

export const mainNavigation: SidebarNavigationItem[] = [
  { label: "Обзор", path: "/dashboard", icon: "dashboard" },
  { label: "Датасеты", path: "/datasets", icon: "datasets" },
  { label: "Транзакции", path: "/transactions", icon: "transactions" },
  { label: "Аналитика", path: "/analytics", icon: "analytics" },
  { label: "ML-эксперименты", path: "/experiments", icon: "experiments" },
  { label: "Отчёты", path: "/reports", icon: "reports" },
];

export const secondaryNavigation: SidebarNavigationItem[] = [
  { label: "Команда", path: "/team", icon: "team" },
  { label: "Настройки", path: "/settings", icon: "settings" },
];

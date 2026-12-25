import { NavLink } from "react-router";
import { Icon } from "../../../../shared/ui/Icon/Icon";
import { mainNavigation, secondaryNavigation, type SidebarNavigationItem } from "./sidebarNavigation";
import styles from "./AppSidebar.module.css";

type SidebarProps = { open: boolean; onClose: () => void };

export function AppSidebar({ open, onClose }: SidebarProps) {
  function renderLink(item: SidebarNavigationItem) {
    return (
      <NavLink key={item.path} to={item.path} onClick={onClose}
        className={({ isActive }) => isActive ? `${styles.link} ${styles.active}` : styles.link}>
        <Icon name={item.icon} />
        {item.label}
      </NavLink>
    );
  }

  return (
    <>
      {open && <button type="button" className={styles.overlay} onClick={onClose}
        tabIndex={-1} aria-label="Скрыть меню" />}
      <aside className={`${styles.sidebar} ${open ? styles.open : ""}`} id="app-navigation">
        <nav aria-label="Основная навигация">{mainNavigation.map(renderLink)}</nav>
        <nav aria-label="Дополнительная навигация">
          {secondaryNavigation.map(renderLink)}
          <NavLink className={`${styles.link} ${styles.mobileAbout}`} onClick={onClose} to="/about">
            <Icon name="info" />О нас
          </NavLink>
        </nav>
      </aside>
    </>
  );
}

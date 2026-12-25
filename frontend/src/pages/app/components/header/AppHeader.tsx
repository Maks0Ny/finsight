import { NavLink } from "react-router";
import { OrganizationSwitcher } from "../../../../features/organization/select";
import { HeaderSearch } from "../../../../features/organization/search";
import { UserMenu } from "../../../../features/profile/user-menu";
import { ThemeSwitcher } from "../../../../features/profile/theme/ThemeSwitcher";
import { Icon } from "../../../../shared/ui/Icon/Icon";
import { HeaderBrand } from "./HeaderBrand";
import styles from "./AppHeader.module.css";

type AppHeaderProps = {
  menuOpen: boolean;
  onToggleMenu: () => void;
};

export function AppHeader({ menuOpen, onToggleMenu }: AppHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.left}>
        <button className={`icon-button ${styles.menuButton}`} type="button" aria-expanded={menuOpen}
          aria-label={menuOpen ? "Закрыть навигацию" : "Открыть навигацию"}
          aria-controls="app-navigation" onClick={onToggleMenu}>
          <Icon name={menuOpen ? "close" : "menu"} size={23} />
        </button>
        <HeaderBrand />
        <OrganizationSwitcher />
      </div>
      <div className={styles.actions}>
        <NavLink className={styles.aboutLink} to="/about">О нас</NavLink>
        <HeaderSearch />
        <div className={styles.theme}><ThemeSwitcher /></div>
        <UserMenu />
      </div>
    </header>
  );
}

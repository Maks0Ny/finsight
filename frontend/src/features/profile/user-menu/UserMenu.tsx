import { Link } from "react-router";
import { useCurrentOrganization } from "../../organization/context";
import { roleNames } from "../../organization/members/members.types";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { useUserMenu } from "./useUserMenu";
import styles from "./UserMenu.module.css";

export function UserMenu() {
  const { isOpen, toggleMenu, closeMenu, logout } = useUserMenu();
  const { user, role } = useCurrentOrganization();
  const fullName = `${user.name} ${user.second_name}`;

  return (
    <div className={styles.wrapper}
      onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget)) closeMenu();
      }}
      onKeyDown={event => {
        if (event.key === "Escape") {
          closeMenu();
          event.currentTarget.querySelector("button")?.focus();
        }
      }}>
      <button className={styles.button} type="button" aria-expanded={isOpen}
        aria-label={`Меню пользователя, ${fullName}`} onClick={toggleMenu}>
        <span className={styles.avatar}>{user.name[0]}{user.second_name[0]}</span>
        <span className={styles.information}>
          <strong>{fullName}</strong>
          <span>{role ? roleNames[role] : user.email}</span>
        </span>
        <Icon name="down" size={16} />
      </button>
      {isOpen && (
        <div className={styles.menu}>
          <strong>{fullName}</strong>
          <small>{user.email}</small>
          <Link to="/profile" onClick={closeMenu}><Icon name="profile" size={18} />Профиль</Link>
          <Link to="/settings" onClick={closeMenu}><Icon name="settings" size={18} />Настройки</Link>
          <button type="button" onClick={logout}><Icon name="logout" size={18} />Выйти</button>
        </div>
      )}
    </div>
  );
}

import { Link, useLocation } from "react-router";
import brandMark from "../../../../assets/brand/finsight-mark.svg";
import { ThemeSwitcher } from "../../../features/profile/theme/ThemeSwitcher";

export function AuthHeader() {
  const isLogin = useLocation().pathname === "/login";

  return (
    <header className="site-header">
      <Link className="brand" to="/">
        <img className="brand__mark" src={brandMark} alt="" />
        <span>FinSight<small>Данные. Аналитика. Результаты.</small></span>
      </Link>
      <nav className="site-header__actions" aria-label="Действия пользователя">
        <Link to="/about" className="site-header__link">О нас</Link>
        <ThemeSwitcher />
        <Link className="secondary" to={isLogin ? "/register" : "/login"}>
          {isLogin ? "Создать аккаунт" : "Войти"}
        </Link>
      </nav>
    </header>
  );
}

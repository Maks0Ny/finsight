import { Link } from "react-router";
import brandMark from "../../../../assets/brand/finsight-mark.svg";

export function AuthFooter() {
  return (
    <footer className="site-footer">
      <div className="site-footer__brand">
        <img className="brand__mark" src={brandMark} alt="" />
        <div><strong>FinSight</strong><span>© 2026. Все права защищены.</span></div>
      </div>
      <nav aria-label="О сервисе">
        <Link to="/about">О проекте</Link>
        <Link to="/privacy">Политика конфиденциальности</Link>
      </nav>
    </footer>
  );
}

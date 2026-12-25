import { Link } from "react-router";
import brandMark from "../../../../../assets/brand/finsight-mark.svg";
import styles from "./HeaderBrand.module.css";

export function HeaderBrand() {
  return (
    <Link to="/dashboard" className={styles.brand}>
      <img src={brandMark} alt="" />
      FinSight
    </Link>
  );
}

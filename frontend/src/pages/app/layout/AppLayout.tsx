import { Outlet } from "react-router";

import { AppHeader } from "../../../pages/app/components/header/AppHeader";
import { AppSidebar } from "../../../pages/app/components/sidebar/AppSidebar";

import styles from "./AppLayout.module.css";

import {
  OrganizationProvider,
} from "../../../features/organization/context";

export function AppLayout() {
  return (
    <OrganizationProvider>
      <div className={styles.app}>
        <AppHeader />

        <div className={styles.body}>
          <AppSidebar />

          <main className={styles.content}>
            <Outlet /> /*Когда URL меняется, React Router прогоняет его через дерево твоих Route и получает плоский массив совпадений от родителя к ребёнку */
          </main>
        </div>
      </div>
    </OrganizationProvider>
  );
}
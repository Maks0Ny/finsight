import { useState } from "react";
import { formatMoney } from "../../../entities/transaction/transaction.format";
import { getRequestError } from "../../../shared/api/useRequest";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { convertAmount, type Conversion } from "./transactionList.api";

type Props = { organizationId: number; datasetId: number; transactionId: number };

export function CurrencyConversion({ organizationId, datasetId, transactionId }: Props) {
  const [data, setData] = useState<Conversion | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function convert() {
    setBusy(true);
    setError("");
    try {
      setData(await convertAmount(organizationId, datasetId, transactionId));
    } catch (reason) {
      setError(getRequestError(reason));
    } finally {
      setBusy(false);
    }
  }

  if (data) return (
    <p role="status">
      <b>{formatMoney(data.amount_rub, "RUB")}</b>
      {" · "}<a href="https://www.cbr.ru/currency_base/daily/" target="_blank" rel="noreferrer">Курс Банка России</a>
      {" от "}{data.rate_date.split("-").reverse().join(".")}
      {" · "}{data.nominal} {data.currency} = {formatMoney(data.rubles, "RUB", 6)}
    </p>
  );
  return (
    <>
      <button className="text-button" type="button" disabled={busy} onClick={convert}>
        {busy ? "Получаем курс…" : "Пересчитать в рубли по курсу ЦБ"}
      </button>
      <FormError message={error} />
    </>
  );
}

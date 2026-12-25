type LoadStateProps = {
  error: string;
  reload: () => void;
  message?: string;
};

export function LoadState({ error, reload, message = "Загружаем данные…" }: LoadStateProps) {
  return (
    <div className="panel empty-state">
      {error ? (
        <>
          <p role="alert">{error}</p>
          <button className="secondary" type="button" onClick={reload}>Повторить</button>
        </>
      ) : <p role="status">{message}</p>}
    </div>
  );
}

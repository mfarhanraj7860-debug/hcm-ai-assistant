import { Link } from "react-router-dom";
import { ApiError } from "../lib/api";
import { Button } from "./Button";

export function ErrorNotice({
  error,
  retry,
}: {
  error: ApiError;
  retry?: () => void;
}) {
  return (
    <div className="app-alert-error mb-5" role="alert">
      <p>{error.message}</p>
      <div className="mt-3 flex items-center gap-4">
        {retry && (
          <Button variant="secondary" className="!min-h-9" onClick={retry}>
            Retry
          </Button>
        )}
        {(error.status === 401 || error.status === 403) && (
          <Link to="/" className="text-sm font-medium text-accent underline">
            Switch role
          </Link>
        )}
      </div>
    </div>
  );
}

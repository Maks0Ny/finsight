import { useCallback, useState } from "react";
import { jobActive } from "../../../shared/api/worker";
import type { Experiment, ExperimentRequest } from "../../../entities/experiment/experiment.types";
import { getRequestError, useRequest } from "../../../shared/api/useRequest";
import { getExperiments, startExperiment } from "./experiment.api";

function active(items: Experiment[]) {
  return items.some(jobActive);
}

export function useExperiments(organizationId: number, datasetId: number, selectedId?: number) {
  const [isRunning, setIsRunning] = useState(false);
  const [runError, setRunError] = useState("");
  const load = useCallback((signal: AbortSignal) => getExperiments(organizationId, datasetId, signal, selectedId),
    [organizationId, datasetId, selectedId]);
  const history = useRequest(load, active);

  async function run(data: ExperimentRequest) {
    if (isRunning) return;
    setIsRunning(true);
    setRunError("");
    try {
      const experiment = await startExperiment(organizationId, datasetId, data);
      history.reload();
      return experiment;
    } catch (error) {
      setRunError(getRequestError(error));
    } finally {
      setIsRunning(false);
    }
  }

  return { history, run, isRunning, runError };
}

import { createContext } from "react";
import type { QuotesResponse } from "./api";

/** The latest delayed prices, loaded once by the app. */
export const QuotesContext = createContext<QuotesResponse | null>(null);

"use client";
import dynamic from "next/dynamic";
import { Skeleton } from "./ui";

const ChartFallback = () => <Skeleton className="h-48 w-full rounded-lg" />;

export const BenchmarkBarChart = dynamic(
  () => import("./ChartsInner").then((m) => m.BenchmarkBarChart),
  { ssr: false, loading: ChartFallback }
);

export const SentimentDonutChart = dynamic(
  () => import("./ChartsInner").then((m) => m.SentimentDonutChart),
  { ssr: false, loading: ChartFallback }
);

export const ModalityBarChart = dynamic(
  () => import("./ChartsInner").then((m) => m.ModalityBarChart),
  { ssr: false, loading: ChartFallback }
);

export const SentimentTrendLineChart = dynamic(
  () => import("./ChartsInner").then((m) => m.SentimentTrendLineChart),
  { ssr: false, loading: ChartFallback }
);

export const CorpusDistributionBarChart = dynamic(
  () => import("./ChartsInner").then((m) => m.CorpusDistributionBarChart),
  { ssr: false, loading: ChartFallback }
);

export const StockComparisonBarChart = dynamic(
  () => import("./ChartsInner").then((m) => m.StockComparisonBarChart),
  { ssr: false, loading: ChartFallback }
);

export const ModelMetricsComparisonChart = dynamic(
  () => import("./ChartsInner").then((m) => m.ModelMetricsComparisonChart),
  { ssr: false, loading: ChartFallback }
);

export const ModelTrainTimeChart = dynamic(
  () => import("./ChartsInner").then((m) => m.ModelTrainTimeChart),
  { ssr: false, loading: ChartFallback }
);

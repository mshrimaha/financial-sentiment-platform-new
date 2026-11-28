"use client";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { sentimentColor } from "@/lib/api";

const TOOLTIP_STYLE = {
  backgroundColor: "#111620",
  border: "1px solid rgba(255,255,255,0.12)",
  borderRadius: "8px",
  fontSize: "12px",
  color: "#E2E8F0",
  boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
};

const AXIS_TICK = { fill: "#64748B", fontSize: 11 };
const CAT_TICK = { fill: "#CBD5E1", fontSize: 11 };
const GRID_STROKE = "rgba(255,255,255,0.05)";

export function BenchmarkBarChart({
  data,
  height = 192,
}: {
  data: { name: string; f1: number; acc: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 4, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} horizontal={false} />
          <XAxis type="number" domain={[0, 100]} tick={AXIS_TICK} axisLine={false} tickLine={false} unit="%" />
          <YAxis type="category" dataKey="name" width={88} tick={CAT_TICK} axisLine={false} tickLine={false} />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            cursor={{ fill: "rgba(255,255,255,0.03)" }}
            formatter={(val: any, name: string) => [`${val}%`, name === "f1" ? "Macro F1" : "Accuracy"]}
          />
          <Bar dataKey="f1" name="f1" radius={[0, 4, 4, 0]} barSize={14} animationDuration={450}>
            {data.map((entry) => (
              <Cell
                key={entry.name}
                fill={entry.name === "Linear SVM" ? "#3B82F6" : "#475569"}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SentimentDonutChart({
  data,
  height = 220,
}: {
  data: { name: string; value: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            innerRadius={54}
            outerRadius={78}
            paddingAngle={2}
            stroke="none"
            animationDuration={450}
          >
            {data.map((d) => (
              <Cell key={d.name} fill={sentimentColor(d.name)} />
            ))}
          </Pie>
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#94A3B8" }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ModalityBarChart({
  data,
  height = 220,
}: {
  data: { name: string; count: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 6, right: 16, left: 4, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} horizontal={false} />
          <XAxis type="number" allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <YAxis type="category" dataKey="name" width={64} tick={CAT_TICK} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Bar dataKey="count" name="Analyses" fill="#3B82F6" radius={[0, 4, 4, 0]} barSize={14} animationDuration={450} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SentimentTrendLineChart({
  data,
  height = 230,
}: {
  data: { date: string; positive: number; neutral: number; negative: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} vertical={false} />
          <XAxis dataKey="date" tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#94A3B8" }} />
          <Line type="monotone" dataKey="positive" name="Positive" stroke="#10B981" strokeWidth={2} dot={{ r: 3 }} animationDuration={450} />
          <Line type="monotone" dataKey="neutral" name="Neutral" stroke="#94A3B8" strokeWidth={2} dot={{ r: 3 }} animationDuration={450} />
          <Line type="monotone" dataKey="negative" name="Negative" stroke="#EF4444" strokeWidth={2} dot={{ r: 3 }} animationDuration={450} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CorpusDistributionBarChart({
  data,
  height = 230,
}: {
  data: { name: string; value: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} vertical={false} />
          <XAxis dataKey="name" tick={CAT_TICK} axisLine={false} tickLine={false} />
          <YAxis tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Bar dataKey="value" name="Tweets" radius={[4, 4, 0, 0]} barSize={36} animationDuration={450}>
            {data.map((d) => (
              <Cell key={d.name} fill={sentimentColor(d.name)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function StockComparisonBarChart({
  data,
  height = 230,
}: {
  data: { name: string; user: number; corpus: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} vertical={false} />
          <XAxis dataKey="name" tick={CAT_TICK} axisLine={false} tickLine={false} />
          <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#94A3B8" }} />
          <Bar dataKey="user" name="Your analyses" radius={[4, 4, 0, 0]} animationDuration={450}>
            {data.map((d) => (
              <Cell key={d.name} fill={sentimentColor(d.name)} />
            ))}
          </Bar>
          <Bar dataKey="corpus" name="Training corpus" fill="#334155" radius={[4, 4, 0, 0]} animationDuration={450} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ModelMetricsComparisonChart({
  data,
  height = 270,
}: {
  data: { name: string; Accuracy: number; "Macro F1": number; Precision: number; Recall: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} vertical={false} />
          <XAxis dataKey="name" tick={CAT_TICK} axisLine={false} tickLine={false} />
          <YAxis domain={[0, 100]} tick={AXIS_TICK} axisLine={false} tickLine={false} unit="%" />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#94A3B8" }} />
          <Bar dataKey="Accuracy" fill="#3B82F6" radius={[4, 4, 0, 0]} animationDuration={450} />
          <Bar dataKey="Macro F1" fill="#38BDF8" radius={[4, 4, 0, 0]} animationDuration={450} />
          <Bar dataKey="Precision" fill="#10B981" radius={[4, 4, 0, 0]} animationDuration={450} />
          <Bar dataKey="Recall" fill="#F59E0B" radius={[4, 4, 0, 0]} animationDuration={450} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ModelTrainTimeChart({
  data,
  height = 270,
}: {
  data: { name: string; seconds: number }[];
  height?: number;
}) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 20, left: 10, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={GRID_STROKE} horizontal={false} />
          <XAxis type="number" tick={AXIS_TICK} axisLine={false} tickLine={false} unit="s" />
          <YAxis type="category" dataKey="name" width={92} tick={CAT_TICK} axisLine={false} tickLine={false} />
          <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
          <Bar dataKey="seconds" name="Train time (s)" fill="#64748B" radius={[0, 4, 4, 0]} barSize={16} animationDuration={450} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

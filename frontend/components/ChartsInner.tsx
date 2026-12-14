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
  backgroundColor: "#101318",
  border: "1px solid rgba(255,255,255,0.14)",
  borderRadius: "6px",
  fontSize: "12px",
  color: "#E4E4E7",
  boxShadow: "0 8px 24px rgba(0,0,0,0.45)",
};

const AXIS_TICK = { fill: "#71717A", fontSize: 11 };
const CAT_TICK = { fill: "#D4D4D8", fontSize: 11 };
const GRID_STROKE = "rgba(255,255,255,0.06)";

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
          <Bar dataKey="f1" name="f1" radius={[0, 3, 3, 0]} barSize={14} isAnimationActive={false}>
            {data.map((entry) => (
              <Cell
                key={entry.name}
                fill={entry.name === "Linear SVM" ? "#E4E4E7" : "#3F3F46"}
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
            isAnimationActive={false}
          >
            {data.map((d) => (
              <Cell key={d.name} fill={sentimentColor(d.name)} />
            ))}
          </Pie>
          <Tooltip contentStyle={TOOLTIP_STYLE} />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#A1A1AA" }} />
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
          <Bar dataKey="count" name="Analyses" fill="#D4D4D8" radius={[0, 3, 3, 0]} barSize={14} isAnimationActive={false} />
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
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#A1A1AA" }} />
          <Line type="monotone" dataKey="positive" name="Positive" stroke="#10B981" strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
          <Line type="monotone" dataKey="neutral" name="Neutral" stroke="#71717A" strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
          <Line type="monotone" dataKey="negative" name="Negative" stroke="#EF4444" strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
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
          <Bar dataKey="value" name="Records" radius={[3, 3, 0, 0]} barSize={36} isAnimationActive={false}>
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
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#A1A1AA" }} />
          <Bar dataKey="user" name="Your analyses" radius={[3, 3, 0, 0]} isAnimationActive={false}>
            {data.map((d) => (
              <Cell key={d.name} fill={sentimentColor(d.name)} />
            ))}
          </Bar>
          <Bar dataKey="corpus" name="Training corpus" fill="#3F3F46" radius={[3, 3, 0, 0]} isAnimationActive={false} />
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
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: "#A1A1AA" }} />
          <Bar dataKey="Accuracy" fill="#E4E4E7" radius={[3, 3, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="Macro F1" fill="#38BDF8" radius={[3, 3, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="Precision" fill="#10B981" radius={[3, 3, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="Recall" fill="#F59E0B" radius={[3, 3, 0, 0]} isAnimationActive={false} />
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
          <Bar dataKey="seconds" name="Train time (s)" fill="#71717A" radius={[0, 3, 3, 0]} barSize={16} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

import React from 'react';
import type { ChartSpec } from '../../types';
import { 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  Tooltip, 
  ResponsiveContainer, 
  Legend, 
  CartesianGrid 
} from 'recharts';
import { TrendingUp } from 'lucide-react';

interface CostChartViewerProps {
  spec: ChartSpec;
}

export const CostChartViewer: React.FC<CostChartViewerProps> = ({ spec }) => {
  if (!spec || !spec.data || spec.data.length === 0) return null;

  return (
    <div className="my-3 rounded-xl bg-white border border-[#DDE2DE] p-4 md:p-5 shadow-subtle space-y-4">
      <div className="flex items-center justify-between border-b border-[#EAEFED] pb-3">
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-md bg-[#E8F2F0] text-[#126D65] flex items-center justify-center">
            <TrendingUp className="w-3.5 h-3.5" />
          </div>
          <span className="text-xs font-bold text-[#191D1B] uppercase tracking-wider">{spec.title}</span>
        </div>
        <span className="text-[10px] px-2 py-0.5 rounded bg-[#F0F2EF] text-[#68716D] font-medium">
          {spec.unit || '₹ INR'}
        </span>
      </div>

      <div className="h-56 w-full pt-1">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={spec.data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#EAEFED" />
            <XAxis dataKey="label" stroke="#68716D" fontSize={10} tickLine={false} />
            <YAxis stroke="#68716D" fontSize={10} tickLine={false} tickFormatter={(v) => `₹${(v / 1000).toFixed(0)}k`} />
            <Tooltip 
              contentStyle={{ backgroundColor: '#FFFFFF', borderColor: '#DDE2DE', borderRadius: '8px', fontSize: '11px', boxShadow: '0 2px 6px rgba(0,0,0,0.06)' }}
              itemStyle={{ color: '#191D1B' }}
              formatter={(val: any) => [`₹${Number(val).toLocaleString()}`, '']}
            />
            <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
            <Bar dataKey="value" name={spec.primary_label || 'Traditional Process'} fill="#8E9893" radius={[4, 4, 0, 0]} />
            <Bar dataKey="secondary_value" name={spec.secondary_label || 'CALDIM Automated Solution'} fill="#126D65" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

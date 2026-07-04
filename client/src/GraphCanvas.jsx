import { useEffect, useRef } from 'react';
import { Graph } from '@antv/g6';

const PALETTE = {
  shadowGrey: '#1a1423',
  midnightViolet: '#372549',
  mauveShadow: '#774c60',
  dustyMauve: '#b75d69',
  almondSilk: '#eacdc2',
};

function toG6(graph) {
  return {
    nodes: graph.nodes.map((n) => ({ id: n.id, data: { label: n.label, description: n.description } })),
    edges: graph.edges.map((e) => ({ id: e.id, source: e.source, target: e.target, data: { label: e.label } })),
  };
}

export default function GraphCanvas({ graph }) {
  const containerRef = useRef(null);
  const graphRef = useRef(null);

  useEffect(() => {
    const g = new Graph({
      container: containerRef.current,
      autoFit: 'view',
      padding: 60,
      data: toG6(graph),
      layout: { type: 'force', preventOverlap: true, nodeSize: 60, linkDistance: 160 },
      node: {
        style: {
          size: 44,
          fill: PALETTE.dustyMauve,
          fillOpacity: 0.9,
          stroke: PALETTE.almondSilk,
          lineWidth: 1.5,
          shadowColor: 'rgba(183, 93, 105, 0.55)',
          shadowBlur: 24,
          labelText: (d) => d.data.label,
          labelPlacement: 'bottom',
          labelFontSize: 13,
          labelFontFamily: 'Space Grotesk',
          labelFill: PALETTE.almondSilk,
          labelBackground: true,
          labelBackgroundFill: PALETTE.shadowGrey,
          labelBackgroundOpacity: 0.7,
          labelBackgroundRadius: 6,
          labelPadding: [2, 8],
        },
        state: {
          active: { fill: PALETTE.almondSilk, stroke: PALETTE.dustyMauve },
        },
      },
      edge: {
        style: {
          stroke: PALETTE.mauveShadow,
          lineWidth: 1.5,
          endArrow: true,
          endArrowSize: 8,
          labelText: (d) => d.data.label || '',
          labelFontSize: 11,
          labelFontFamily: 'Space Grotesk',
          labelFill: PALETTE.almondSilk,
          labelOpacity: 0.75,
          labelBackground: true,
          labelBackgroundFill: PALETTE.midnightViolet,
          labelBackgroundOpacity: 0.85,
          labelBackgroundRadius: 4,
          labelPadding: [1, 6],
        },
      },
      behaviors: ['drag-canvas', 'zoom-canvas', 'drag-element', { type: 'hover-activate', degree: 1 }],
    });
    g.render();
    graphRef.current = g;
    return () => {
      g.destroy();
      graphRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const g = graphRef.current;
    if (!g || g.destroyed) return;
    g.setData(toG6(graph));
    g.render();
  }, [graph]);

  const empty = graph.nodes.length === 0;

  return (
    <div className="canvas-area">
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      {empty && (
        <div className="canvas-empty">
          <div className="big">Nothing here yet</div>
          <div>Tell the assistant to add your first node →</div>
        </div>
      )}
    </div>
  );
}

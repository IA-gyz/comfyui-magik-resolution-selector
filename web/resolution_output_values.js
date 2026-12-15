import { app } from '../../scripts/app.js';
import { computeResolution } from './resolution_math.mjs';
import { NODE_TYPES, readResolutions, wrapNodeHooks } from './node_shared.mjs';

function refreshLabels(node) {
  const resolutions = readResolutions(node, computeResolution);
  if (!resolutions) return;
  const labels = resolutions.flat();

  const outputs = node.outputs ?? [];
  outputs.forEach((out, i) => {
    if (out && labels[i] !== undefined) out.label = `${out.name}: ${labels[i]}`;
  });

  const min = node.computeSize();
  if (node.size[0] < min[0] || node.size[1] < min[1]) {
    node.setSize([Math.max(node.size[0], min[0]), Math.max(node.size[1], min[1])]);
  }
  node.graph?.setDirtyCanvas?.(true, true);
}

app.registerExtension({
  name: 'magik.resolution.selector.outputValues',
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (!NODE_TYPES.has(nodeData.name)) return;
    wrapNodeHooks(nodeType, {
      onWidgetChange: refreshLabels,
      onConfigure: refreshLabels,
      onExecuted: refreshLabels,
    });
  },
});
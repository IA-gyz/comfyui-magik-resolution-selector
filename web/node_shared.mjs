// Shared scaffolding for the Magik Resolution Selector frontend extensions.
// Holds the node/widget allow-lists and the prototype-hook wrapping used by
// resolution_output_values.js and resolution_aspect_preview.js, so new hooks
// or widgets only need to change in one place.

export const NODE_TYPES = new Set([
  'MagikResolutionSelector',
  'MagikTwoResolutionsSelector',
  'MagikThreeResolutionsSelector',
]);

export const VALUE_WIDGETS = new Set([
  'asp',
  'megapixels', 'multiple',
  'megapixels_1', 'multiple_1',
  'megapixels_2', 'multiple_2',
  'megapixels_3', 'multiple_3',
]);

// Returns [[w, h], ...] derived from the node's current widget values, or
// null when the node is not in a state where resolutions can be computed
// (missing asp widget, no outputs, or an invalid preset).
export function readResolutions(node, computeResolution) {
  const values = {};
  for (const w of node.widgets ?? []) values[w.name] = w.value;
  if (values.asp === undefined) return null;

  const count = Math.floor((node.outputs ?? []).length / 2);
  if (!count) return null;

  const resolutions = [];
  for (let i = 1; i <= count; i++) {
    const suffix = count === 1 ? '' : `_${i}`;
    const mp = values[`megapixels${suffix}`];
    const m = values[`multiple${suffix}`];
    if (mp === undefined || m === undefined) return null;
    try {
      resolutions.push(computeResolution(values.asp, mp, m));
    } catch {
      return null;
    }
  }
  return resolutions;
}

// Wraps the standard node prototype hooks. Each callback is optional; only
// the provided hooks are wrapped. `onWidgetChange` additionally wraps the
// callbacks of all VALUE_WIDGETS so changes refresh immediately.
export function wrapNodeHooks(nodeType, {
  onWidgetChange,
  onConfigure,
  onExecuted,
  onDrawBackground,
} = {}) {
  const proto = nodeType.prototype;

  if (onWidgetChange) {
    const origCreated = proto.onNodeCreated;
    proto.onNodeCreated = function () {
      const node = this;
      const r = origCreated?.apply(this, arguments);
      for (const w of node.widgets ?? []) {
        if (!VALUE_WIDGETS.has(w.name)) continue;
        const origCallback = w.callback;
        w.callback = function (...args) {
          const res = origCallback?.apply(this, args);
          onWidgetChange(node);
          return res;
        };
      }
      onWidgetChange(node);
      return r;
    };
  }

  if (onConfigure) {
    const origConfigure = proto.onConfigure;
    proto.onConfigure = function (...args) {
      const r = origConfigure?.apply(this, args);
      setTimeout(() => onConfigure(this), 0);
      return r;
    };
  }

  if (onExecuted) {
    const origExecuted = proto.onExecuted;
    proto.onExecuted = function (...args) {
      const r = origExecuted?.apply(this, args);
      onExecuted(this);
      return r;
    };
  }

  if (onDrawBackground) {
    const origDrawBackground = proto.onDrawBackground;
    proto.onDrawBackground = function (ctx) {
      const r = origDrawBackground?.apply(this, arguments);
      onDrawBackground(this, ctx);
      return r;
    };
  }
}
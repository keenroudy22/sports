// Runs the interface tests with the clock moved ahead: SHIFT_DAYS=30 NODE_OPTIONS="--require ./tests/clock-ahead.cjs".
// A fixture with a fixed date passes today and fails next week, and a failing hosted build freezes the site (Dec 3).
const Real = Date, ahead = Number(process.env.SHIFT_DAYS || 0) * 86400000;
globalThis.Date = class extends Real {
  constructor(...args) { args.length ? super(...args) : super(Real.now() + ahead); }
  static now() { return Real.now() + ahead; }
};

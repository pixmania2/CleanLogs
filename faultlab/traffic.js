// Sends the same sequence of orders on every run, so that runs can be compared.
import http from 'k6/http';
import exec from 'k6/execution';

const RATE = 3;
const PEAK_RATE = 7;
const HEADERS = { headers: { 'Content-Type': 'application/json' }, timeout: '10s' };
const ORDERS = [
  ['noodle-bar', 'ramen', 1],
  ['spice-route', 'paneer-tikka', 2],
  ['noodle-bar', 'gyoza', 2],
  ['spice-route', 'dal-makhani', 3],
  ['spice-route', 'garlic-naan', 4],
  ['noodle-bar', 'party-platter', 1],
  ['noodle-bar', 'ramen', 3],
];
const LARGE_ORDER = ['noodle-bar', 'party-platter', 5]; // Declined by the payment provider.

// PEAK_AFTER and DURATION are in seconds. Traffic stays level unless PEAK_AFTER is set.
const duration = Number(__ENV.DURATION || 60);
const peakAfter = Number(__ENV.PEAK_AFTER || 0);
const peak = [
  { target: RATE, duration: `${peakAfter}s` },
  { target: PEAK_RATE, duration: '20s' },
  { target: PEAK_RATE, duration: `${duration}s` },
];

export const options = {
  scenarios: {
    customers: {
      executor: 'ramping-arrival-rate',
      startRate: RATE,
      preAllocatedVUs: 100,
      stages: peakAfter ? peak : [{ target: RATE, duration: `${duration}s` }],
    },
  },
};

export default function () {
  const visit = exec.scenario.iterationInTest;
  const customerId = `customer-${visit % 1000}`;
  const [restaurantId, itemId, quantity] =
    visit % 25 === 24 ? LARGE_ORDER : ORDERS[visit % ORDERS.length];
  const order = { customerId, restaurantId, items: [{ itemId, quantity }] };

  const placed = http.post('http://order:8080/orders', JSON.stringify(order), HEADERS);
  if (placed.status === 201) {
    http.get(`http://order:8080/orders/${placed.json('id')}`, {
      ...HEADERS,
      tags: { name: 'order status' },
    });
  }
  http.get(`http://order:8080/orders?customerId=${customerId}`, {
    ...HEADERS,
    tags: { name: 'order history' },
  });
}

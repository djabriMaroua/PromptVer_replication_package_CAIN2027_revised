// WebSocket client for real-time updates
const ws = new WebSocket(`ws://${location.host}/api/ws/`);
ws.onmessage = (e) => {
  const data = JSON.parse(e.data);
  if (data.type === 'update') console.log('Update', data);
};

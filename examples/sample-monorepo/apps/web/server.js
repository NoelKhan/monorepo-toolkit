import express from 'express';
import { button } from '@acme/design-system';

const app = express();

app.get('/', (req, res) => res.send(button('Pay now')));
app.get('/api/session', (req, res) => res.json({ user: null }));
app.post('/api/checkout', (req, res) => res.status(202).end());

app.listen(3000);

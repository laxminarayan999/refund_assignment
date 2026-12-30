/**
 * React Ink terminal UI for Chai Corner Café refunds.
 *
 * This file only handles presentation and input. Every SOP question, boundary,
 * and decision is delegated to the Python core through refund_bridge.py.
 */

import React, { useEffect, useRef, useState } from 'react';
import { Box, Text, render, useInput } from 'ink';
import TextInput from 'ink-text-input';
import SelectInput from 'ink-select-input';
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const h = React.createElement;
const BRIDGE_PATH = fileURLToPath(new URL('./refund_bridge.py', import.meta.url));

const STEPS = [
  {
    field: 'purchase_date',
    label: 'Purchase date',
    hint: 'YYYY-MM-DD',
    placeholder: '2026-12-20',
    kind: 'text',
  },
  {
    field: 'request_date',
    label: 'Refund request date',
    hint: 'YYYY-MM-DD (not before purchase)',
    placeholder: '2026-12-24',
    kind: 'text',
  },
  {
    field: 'amount',
    label: 'Refund amount',
    hint: 'INR (₹), greater than zero',
    placeholder: '250 or 500.50',
    kind: 'text',
  },
  {
    field: 'bill_present',
    label: 'Was the bill shown?',
    hint: 'Use arrow keys and Enter',
    kind: 'select',
    items: [
      { label: 'Yes  - bill shown', value: 'yes' },
      { label: 'No   - bill not shown', value: 'no' },
    ],
  },
  {
    field: 'opened',
    label: 'Was the food or drink opened?',
    hint: 'Use arrow keys and Enter',
    kind: 'select',
    items: [
      { label: 'No   - sealed / unopened', value: 'no' },
      { label: 'Yes  - already opened', value: 'yes' },
    ],
  },
  {
    field: 'payment_method',
    label: 'Original payment method',
    hint: 'Refund is returned the same way (SOP rule 5)',
    kind: 'select',
    items: [
      { label: 'Cash', value: 'cash' },
      { label: 'UPI', value: 'UPI' },
    ],
  },
];

const DECISION_COLORS = {
  Approve: 'green',
  'Ask manager': 'yellow',
  Reject: 'red',
};

const DECISION_BADGES = {
  Approve: '[  APPROVE  ]',
  'Ask manager': '[ ASK MANAGER ]',
  Reject: '[  REJECT  ]',
};

function createBridge() {
  const child = spawn(process.env.PYTHON || 'python', [BRIDGE_PATH], {
    stdio: ['pipe', 'pipe', 'pipe'],
    windowsHide: true,
  });
  const reader = createInterface({ input: child.stdout });
  const pending = [];
  let closed = false;

  const failAll = (error) => {
    while (pending.length > 0) {
      pending.shift().reject(error);
    }
  };

  reader.on('line', (line) => {
    const request = pending.shift();
    if (!request) return;
    try {
      request.resolve(JSON.parse(line));
    } catch {
      request.reject(new Error(`Unexpected core response: ${line}`));
    }
  });
  child.on('error', (error) => {
    closed = true;
    failAll(error);
  });
  child.on('exit', (code) => {
    closed = true;
    failAll(new Error(`Refund core stopped (exit code ${code}).`));
  });

  return {
    call(payload) {
      if (closed) {
        return Promise.reject(new Error('Refund core is not running.'));
      }
      return new Promise((resolve, reject) => {
        const entry = { resolve, reject };
        pending.push(entry);
        child.stdin.write(`${JSON.stringify(payload)}\n`, (error) => {
          if (!error) return;
          const index = pending.indexOf(entry);
          if (index !== -1) {
            pending.splice(index, 1);
            reject(error);
          }
        });
      });
    },
    close() {
      if (closed) return;
      closed = true;
      failAll(new Error('Refund core closed.'));
      try {
        child.stdin.end();
      } catch {
        // Already closed.
      }
      child.kill();
      reader.close();
    },
  };
}

function Logo() {
  const lines = [
    '        ( (',
    '         ) )',
    '      .----------.',
    '      |  ~  ~  ~ |]',
    '      |   CHAI   | |',
    '      |__________|/',
    '       \\________/',
  ];
  return h(
    Box,
    { flexDirection: 'column', alignItems: 'center', marginBottom: 1 },
    lines.map((line, index) =>
      h(Text, { key: index, color: 'yellow', bold: true }, line)
    )
  );
}

function Header() {
  return h(
    Box,
    {
      flexDirection: 'column',
      alignItems: 'center',
      borderStyle: 'round',
      borderColor: 'yellow',
      paddingX: 3,
      paddingY: 1,
      marginBottom: 1,
    },
    h(Logo),
    h(Text, { color: 'cyan', bold: true }, 'CHAI CORNER CAFÉ  -  CUSTOMER REFUNDS'),
    h(Text, { dimColor: true }, 'Source of truth: Cafe refund SOP.pdf')
  );
}

function Progress({ completed }) {
  const width = 20;
  const filled = Math.round((completed / STEPS.length) * width);
  return h(
    Box,
    { marginBottom: 1 },
    h(Text, { color: 'yellow' }, 'Progress  '),
    h(Text, { color: 'green' }, '█'.repeat(filled)),
    h(Text, { dimColor: true }, '░'.repeat(width - filled)),
    h(Text, { dimColor: true }, `  ${completed}/${STEPS.length}`)
  );
}

function AnswerSummary({ answers, count }) {
  if (count === 0) return null;
  return h(
    Box,
    {
      flexDirection: 'column',
      borderStyle: 'single',
      borderColor: 'gray',
      paddingX: 2,
      marginBottom: 1,
    },
    STEPS.slice(0, count).map((step) =>
      h(
        Text,
        { key: step.field },
        h(Text, { dimColor: true }, `${step.label}: `),
        h(Text, { color: 'cyan' }, String(answers[step.field]))
      )
    )
  );
}

function SelectIndicator({ isSelected }) {
  return h(Text, { color: isSelected ? 'green' : 'gray' }, isSelected ? '> ' : '  ');
}

function SelectItem({ label, isSelected }) {
  return h(Text, { color: isSelected ? 'cyan' : 'white', bold: isSelected }, label);
}

function QuestionPanel({ step, draft, setDraft, error, onValue, busy }) {
  const current = STEPS[step];
  return h(
    Box,
    {
      flexDirection: 'column',
      borderStyle: 'round',
      borderColor: 'cyan',
      paddingX: 2,
      paddingY: 1,
      marginBottom: 1,
    },
    h(
      Text,
      { bold: true },
      h(Text, { color: 'yellow' }, `Step ${step + 1} of ${STEPS.length}`),
      h(Text, { color: 'white' }, `  -  ${current.label}`)
    ),
    h(Text, { dimColor: true }, current.hint),
    h(
      Box,
      { marginTop: 1 },
      h(Text, { color: 'yellow' }, '> '),
      current.kind === 'text'
        ? h(TextInput, {
            value: draft,
            onChange: setDraft,
            onSubmit: (value) => onValue(current.field, value),
            placeholder: current.placeholder,
          })
        : h(SelectInput, {
            items: current.items,
            isFocused: !busy,
            onSelect: (item) => onValue(current.field, item.value),
            indicatorComponent: SelectIndicator,
            itemComponent: SelectItem,
          })
    ),
    error ? h(Text, { color: 'red', bold: true }, `! ${error}`) : null
  );
}

function ResultPanel({ result, answers }) {
  const color = DECISION_COLORS[result.decision] || 'white';
  const badge = DECISION_BADGES[result.decision] || result.decision;
  return h(
    Box,
    {
      flexDirection: 'column',
      borderStyle: 'double',
      borderColor: color,
      paddingX: 2,
      paddingY: 1,
      marginBottom: 1,
    },
    h(Text, { color, bold: true }, `Decision: ${badge}`),
    h(Text, { dimColor: true }, ' '),
    h(Text, {}, 'Reason: ', h(Text, { color: 'white' }, result.reason)),
    h(
      Text,
      {},
      'Refund payment method: ',
      h(Text, { color: 'cyan', bold: true }, result.payment_method),
      h(Text, { dimColor: true }, ' (same as original payment)')
    ),
    result.decision === 'Ask manager'
      ? h(
          Text,
          { color: 'yellow', bold: true },
          'Status: Pending - do not issue the refund until a manager approves.'
        )
      : null,
    h(Text, { dimColor: true }, ' '),
    h(
      Text,
      { dimColor: true },
      `Requested: ${answers.purchase_date} -> ${answers.request_date}  |  ₹${answers.amount}`
    )
  );
}

function App({ bridge, onDone }) {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [draft, setDraft] = useState('');
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  useInput((input, key) => {
    if (key.ctrl && input === 'c') {
      onDone();
    }
  });

  useEffect(() => () => bridge.close(), [bridge]);

  useEffect(() => {
    if (step < STEPS.length || result || error) return;
    let cancelled = false;
    bridge
      .call({ action: 'evaluate', request: answers })
      .then((response) => {
        if (cancelled) return;
        if (!response.ok) {
          setError(response.error || 'Could not evaluate the refund.');
          return;
        }
        setResult(response.result);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [bridge, step, answers, result, error]);

  const handleValue = async (field, value) => {
    if (busy) return;
    setError(null);
    setBusy(true);
    try {
      const response = await bridge.call({
        action: 'parse',
        field,
        value,
        context: { purchase_date: answers.purchase_date },
      });
      if (!response.ok) {
        setError(response.error || 'Invalid input.');
        setDraft('');
        return;
      }
      setAnswers((previous) => ({ ...previous, [field]: response.value }));
      setDraft('');
      setStep((previous) => previous + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const startAnother = () => {
    setStep(0);
    setAnswers({});
    setDraft('');
    setError(null);
    setResult(null);
    setBusy(false);
  };

  return h(
    Box,
    { flexDirection: 'column' },
    h(Header),
    result
      ? h(
          Box,
          { flexDirection: 'column' },
          h(ResultPanel, { result, answers }),
          h(
            Text,
            { dimColor: true, marginBottom: 1 },
            'Press Enter below to choose what to do next.'
          ),
          h(SelectInput, {
            items: [
              { label: 'Process another refund', value: 'yes' },
              { label: 'Goodbye', value: 'no' },
            ],
            onSelect: (item) => {
              if (item.value === 'yes') {
                startAnother();
              } else {
                onDone();
              }
            },
            indicatorComponent: SelectIndicator,
            itemComponent: SelectItem,
          })
        )
      : h(
          Box,
          { flexDirection: 'column' },
          h(Progress, { completed: step }),
          h(AnswerSummary, { answers, count: step }),
          step < STEPS.length
            ? h(QuestionPanel, {
                step,
                draft,
                setDraft,
                error,
                onValue: handleValue,
                busy,
              })
            : h(
                Box,
                { flexDirection: 'column', borderStyle: 'round', borderColor: 'yellow', paddingX: 2, paddingY: 1 },
                h(Text, { color: 'yellow' }, error ? `! ${error}` : 'Checking SOP rules...')
              )
        )
  );
}

export { App, createBridge };

function main() {
  if (!process.stdin.isTTY) {
    console.error('Run "npm start" in an interactive terminal so the Ink UI can read input.');
    process.exit(1);
  }
  const bridge = createBridge();
  let instance;
  const onDone = () => {
    bridge.close();
    instance.unmount();
    console.log('Goodbye. Enjoy your chai!');
  };
  instance = render(h(App, { bridge, onDone }));
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  main();
}

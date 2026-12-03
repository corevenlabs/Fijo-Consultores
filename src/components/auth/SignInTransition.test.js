import { act, fireEvent, render, screen } from '@testing-library/react';
import SignInTransition from './SignInTransition';

beforeEach(() => {
  jest.useFakeTimers('modern');
  jest.spyOn(document, 'hidden', 'get').mockReturnValue(false);
});
afterEach(() => {
  jest.clearAllTimers();
  jest.useRealTimers();
  jest.restoreAllMocks();
});

test('draws the complete logo, fills it, holds it, and only then completes access', () => {
  const complete = jest.fn();
  const { container } = render(<SignInTransition onComplete={complete} />);
  expect(screen.getByRole('img', { name: 'Logo de Fijo Consultores' })).toBeInTheDocument();
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
  const outlines = container.querySelector('.fijo-loader-outlines');
  const fills = container.querySelector('.fijo-loader-fills');
  act(() => { jest.advanceTimersByTime(1350); });
  expect(outlines.style.opacity).toBe('1');
  expect(fills.style.opacity).toBe('0');
  act(() => { jest.advanceTimersByTime(200); });
  expect(Number(fills.style.opacity)).toBeGreaterThan(.2);
  expect(Number(fills.style.opacity)).toBeLessThan(.8);
  act(() => { jest.advanceTimersByTime(200); });
  expect(fills.style.opacity).toBe('1');
  expect(outlines.style.opacity).toBe('0');
  expect(complete).not.toHaveBeenCalled();
  act(() => { jest.advanceTimersByTime(800); });
  expect(complete).toHaveBeenCalledTimes(1);
});

test('hidden tabs suspend the animation and unmount cancels completion', () => {
  const complete = jest.fn();
  let hidden = false;
  jest.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden);
  const { unmount } = render(<SignInTransition onComplete={complete} />);
  act(() => { jest.advanceTimersByTime(800); });
  hidden = true;
  fireEvent(document, new Event('visibilitychange'));
  act(() => { jest.advanceTimersByTime(10000); });
  expect(complete).not.toHaveBeenCalled();
  hidden = false;
  fireEvent(document, new Event('visibilitychange'));
  act(() => { jest.advanceTimersByTime(1000); });
  expect(complete).not.toHaveBeenCalled();
  unmount();
  act(() => { jest.advanceTimersByTime(10000); });
  expect(complete).not.toHaveBeenCalled();
});

test('reduced motion shows the filled logo and completes without playback', () => {
  const complete = jest.fn();
  const original = window.matchMedia;
  window.matchMedia = jest.fn(() => ({ matches: true, addEventListener: jest.fn(), removeEventListener: jest.fn() }));
  try {
    const { container } = render(<SignInTransition onComplete={complete} />);
    expect(container.querySelector('.fijo-loader-fills').style.opacity).toBe('1');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    act(() => { jest.advanceTimersByTime(650); });
    expect(complete).toHaveBeenCalledTimes(1);
  } finally {
    window.matchMedia = original;
  }
});

/**
 * Google Play purchase flow.
 *
 * The order matters and is not negotiable:
 *   1. Play reports a purchase.
 *   2. Our server verifies it with Google and credits coins.
 *   3. Only then do we finish the transaction as a consumable.
 *
 * Finishing before the server confirms would consume the token and lose the
 * purchase if our call failed. Never finishing means Google auto-refunds after
 * three days. Step 3 must happen, and it must happen last.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { useIAP, type Purchase, type PurchaseError } from 'react-native-iap';

import { api } from '@/api/client';
import type { CoinPack } from '@/api/types';

export type PurchaseState =
  | { status: 'idle' }
  | { status: 'purchasing'; productId: string }
  | { status: 'verifying'; productId: string }
  | { status: 'granted'; productId: string; coinsGranted: number; balance: number }
  | { status: 'failed'; message: string };

function tokenOf(purchase: Purchase): string | null {
  // The unified field is preferred; the Android-specific one is the fallback
  // for older Play Billing responses.
  const unified = (purchase as { purchaseToken?: string | null }).purchaseToken;
  const android = (purchase as { purchaseTokenAndroid?: string | null }).purchaseTokenAndroid;
  return unified ?? android ?? null;
}

export function useBilling(packs: CoinPack[], onBalance: (coins: number) => void) {
  const [state, setState] = useState<PurchaseState>({ status: 'idle' });
  // Guards against the listener firing twice for one token, which Play does
  // on reconnects.
  const inFlight = useRef<Set<string>>(new Set());

  const redeem = useCallback(
    async (purchase: Purchase) => {
      const token = tokenOf(purchase);
      const productId = purchase.productId ?? '';

      if (!token) {
        setState({ status: 'failed', message: 'Play did not return a purchase token.' });
        return;
      }
      if (inFlight.current.has(token)) return;
      inFlight.current.add(token);

      setState({ status: 'verifying', productId });
      try {
        const result = await api.redeemPurchase(productId, token);
        onBalance(result.coins);

        // Consume it so the same coin pack can be bought again.
        await finishTransaction({ purchase, isConsumable: true });

        setState({
          status: 'granted',
          productId,
          coinsGranted: result.coins_granted,
          balance: result.coins,
        });
      } catch (error) {
        // Deliberately NOT finished: leaving the transaction open means Play
        // replays it on next launch and we get another chance to credit it.
        inFlight.current.delete(token);
        setState({
          status: 'failed',
          message:
            (error as Error).message ||
            'We could not confirm that purchase. It will retry next time you open the app.',
        });
      }
    },
    [onBalance],
  );

  const { connected, products, fetchProducts, requestPurchase, finishTransaction, getAvailablePurchases, availablePurchases } =
    useIAP({
      onPurchaseSuccess: (purchase) => void redeem(purchase),
      onPurchaseError: (error: PurchaseError) => {
        const cancelled = String(error?.code ?? '').includes('USER_CANCEL');
        setState(
          cancelled
            ? { status: 'idle' }
            : { status: 'failed', message: error?.message ?? 'The purchase did not complete.' },
        );
      },
    });

  useEffect(() => {
    if (!connected || packs.length === 0) return;
    void fetchProducts({ skus: packs.map((p) => p.product_id), type: 'in-app' });
    // Any purchase left unfinished by a previous session — a crash mid-flow, a
    // failed verify — replays here and gets credited.
    void getAvailablePurchases();
  }, [connected, packs, fetchProducts, getAvailablePurchases]);

  useEffect(() => {
    for (const purchase of availablePurchases) {
      const token = tokenOf(purchase);
      if (token && !inFlight.current.has(token)) void redeem(purchase);
    }
  }, [availablePurchases, redeem]);

  const buy = useCallback(
    async (productId: string) => {
      if (!connected) {
        setState({ status: 'failed', message: 'The Play Store is not available right now.' });
        return;
      }
      setState({ status: 'purchasing', productId });
      try {
        await requestPurchase({
          type: 'in-app',
          request: {
            google: { skus: [productId] },
            apple: { sku: productId },
          },
        });
      } catch (error) {
        setState({ status: 'failed', message: (error as Error).message ?? 'Could not start checkout.' });
      }
    },
    [connected, requestPurchase],
  );

  const reset = useCallback(() => setState({ status: 'idle' }), []);

  /** Localized store price per SKU, e.g. "£3.99". Empty until Play responds. */
  const priceFor = useCallback(
    (productId: string) => products.find((p) => p.id === productId)?.displayPrice ?? '',
    [products],
  );

  return {
    // Play Billing does not exist on web; screens use this to hide the store.
    available: Platform.OS === 'android' || Platform.OS === 'ios',
    connected,
    state,
    buy,
    reset,
    priceFor,
  };
}

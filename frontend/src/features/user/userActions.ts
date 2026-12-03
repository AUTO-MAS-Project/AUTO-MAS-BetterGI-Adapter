import type { PluginPanelContext } from '@auto-mas/host'
import type { useBetterGiAccount } from '../../shared/api'
import type { translate, useOperationStatus } from '../../shared/operations'

export type UserActions = ReturnType<typeof useBetterGiAccount> &
  Pick<ReturnType<typeof useOperationStatus>, 'disabled' | 'report' | 'runOperation'> & {
    panel: PluginPanelContext
    t: (key: string, params?: Parameters<typeof translate>[2]) => string
  }

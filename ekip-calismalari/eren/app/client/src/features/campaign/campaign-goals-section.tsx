import { View } from 'react-native';

import type { CampaignGoal } from '@/api/types';
import { Card, Choice, SectionTitle } from '@/ui/components';

import { styles } from './campaign-workspace.styles';
import { goalOptions } from './campaign-workspace-utils';

interface CampaignGoalsSectionProps {
  goals: CampaignGoal[];
  disabled: boolean;
  onToggle(goal: CampaignGoal): void;
}

export function CampaignGoalsSection({
  goals,
  disabled,
  onToggle,
}: CampaignGoalsSectionProps) {
  return (
    <Card>
      <SectionTitle
        eyebrow="2 · AMAÇ"
        title="Önceliklerini sırala"
        description="Seçtiğin sıra karar puanını doğrudan etkiler. Seçimi kaldırmak için tekrar dokun."
      />
      <View style={styles.stack}>
        {goalOptions.map((goal) => {
          const index = goals.indexOf(goal.value);
          return (
            <Choice
              key={goal.value}
              title={goal.title}
              subtitle={goal.detail}
              selected={index >= 0}
              badge={index >= 0 ? index + 1 : '–'}
              disabled={disabled}
              onPress={() => onToggle(goal.value)}
            />
          );
        })}
      </View>
    </Card>
  );
}

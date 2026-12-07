"""Financial rule engine for S&T guideline compliance."""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class RuleSeverity(Enum):
    """Rule violation severity levels."""
    ERROR = "error"  # Must be fixed
    WARNING = "warning"  # Should be reviewed
    INFO = "info"  # Informational


@dataclass
class RuleViolation:
    """Represents a rule violation."""
    rule_name: str
    severity: RuleSeverity
    message: str
    actual_value: Any
    expected_value: Any
    section: Optional[str] = None


@dataclass
class FinancialRule:
    """Defines a financial rule."""
    name: str
    description: str
    severity: RuleSeverity
    check_function: callable


class FinancialRuleEngine:
    """Engine for validating financial rules against S&T guidelines."""
    
    def __init__(self):
        """Initialize the rule engine with default S&T guidelines."""
        self.rules: List[FinancialRule] = []
        self._initialize_default_rules()
    
    def _initialize_default_rules(self):
        """Initialize default S&T guideline rules."""
        
        # Rule 1: Overhead percentage limit (typically 10-15% of total budget)
        def check_overhead(budget_data: Dict[str, Any]) -> Optional[RuleViolation]:
            budget_breakdown = budget_data.get("budget_breakdown", {}) or {}
            budget_total = budget_data.get("budget_total", 0) or 0
            overhead = budget_breakdown.get("overhead", 0) or 0
            
            if budget_total == 0 or overhead is None or budget_total is None:
                return None
            
            overhead_percentage = (overhead / budget_total) * 100
            max_overhead_percentage = 15.0  # S&T guideline: max 15% overhead
            
            if overhead_percentage > max_overhead_percentage:
                return RuleViolation(
                    rule_name="overhead_limit",
                    severity=RuleSeverity.ERROR,
                    message=f"Overhead percentage ({overhead_percentage:.2f}%) exceeds maximum allowed ({max_overhead_percentage}%)",
                    actual_value=overhead_percentage,
                    expected_value=max_overhead_percentage,
                    section="budget"
                )
            elif overhead_percentage > 12.0:  # Warning threshold
                return RuleViolation(
                    rule_name="overhead_warning",
                    severity=RuleSeverity.WARNING,
                    message=f"Overhead percentage ({overhead_percentage:.2f}%) is high, recommended to keep below 12%",
                    actual_value=overhead_percentage,
                    expected_value=12.0,
                    section="budget"
                )
            return None
        
        self.rules.append(FinancialRule(
            name="overhead_limit",
            description="Check if overhead percentage is within S&T guidelines (max 15%)",
            severity=RuleSeverity.ERROR,
            check_function=check_overhead
        ))
        
        # Rule 2: Equipment justification (equipment should not exceed 50% of total budget without justification)
        def check_equipment_ratio(budget_data: Dict[str, Any]) -> Optional[RuleViolation]:
            budget_breakdown = budget_data.get("budget_breakdown", {}) or {}
            budget_total = budget_data.get("budget_total", 0) or 0
            equipment = budget_breakdown.get("equipment", 0) or 0
            
            if budget_total == 0 or equipment is None or budget_total is None:
                return None
            
            equipment_percentage = (equipment / budget_total) * 100
            max_equipment_percentage = 50.0  # S&T guideline: max 50% without special justification
            
            if equipment_percentage > max_equipment_percentage:
                return RuleViolation(
                    rule_name="equipment_ratio",
                    severity=RuleSeverity.WARNING,
                    message=f"Equipment cost ({equipment_percentage:.2f}%) exceeds recommended limit ({max_equipment_percentage}%). Special justification required.",
                    actual_value=equipment_percentage,
                    expected_value=max_equipment_percentage,
                    section="budget"
                )
            return None
        
        self.rules.append(FinancialRule(
            name="equipment_ratio",
            description="Check if equipment cost is within reasonable limits",
            severity=RuleSeverity.WARNING,
            check_function=check_equipment_ratio
        ))
        
        # Rule 3: Manpower cost reasonableness (typically 30-60% of total budget)
        def check_manpower_ratio(budget_data: Dict[str, Any]) -> Optional[RuleViolation]:
            budget_breakdown = budget_data.get("budget_breakdown", {}) or {}
            budget_total = budget_data.get("budget_total", 0) or 0
            manpower = budget_breakdown.get("manpower", 0) or 0
            
            if budget_total == 0 or manpower is None or budget_total is None:
                return None
            
            manpower_percentage = (manpower / budget_total) * 100
            min_manpower_percentage = 20.0  # Minimum expected
            max_manpower_percentage = 70.0  # Maximum reasonable
            
            if manpower_percentage < min_manpower_percentage:
                return RuleViolation(
                    rule_name="manpower_low",
                    severity=RuleSeverity.WARNING,
                    message=f"Manpower cost ({manpower_percentage:.2f}%) is unusually low. Verify if all personnel costs are included.",
                    actual_value=manpower_percentage,
                    expected_value=min_manpower_percentage,
                    section="budget"
                )
            elif manpower_percentage > max_manpower_percentage:
                return RuleViolation(
                    rule_name="manpower_high",
                    severity=RuleSeverity.WARNING,
                    message=f"Manpower cost ({manpower_percentage:.2f}%) is very high. Ensure equipment and other costs are properly allocated.",
                    actual_value=manpower_percentage,
                    expected_value=max_manpower_percentage,
                    section="budget"
                )
            return None
        
        self.rules.append(FinancialRule(
            name="manpower_ratio",
            description="Check if manpower cost is within reasonable range",
            severity=RuleSeverity.WARNING,
            check_function=check_manpower_ratio
        ))
        
        # Rule 4: Minimum budget threshold (typically proposals should be above a certain amount)
        def check_minimum_budget(budget_data: Dict[str, Any]) -> Optional[RuleViolation]:
            budget_total = budget_data.get("budget_total", 0) or 0
            min_budget = 100000  # Minimum budget threshold (1 lakh INR or adjust as needed)
            
            if budget_total is None or budget_total == 0:
                return None
            
            if 0 < budget_total < min_budget:
                return RuleViolation(
                    rule_name="minimum_budget",
                    severity=RuleSeverity.INFO,
                    message=f"Budget ({budget_total:,.0f}) is below typical minimum threshold ({min_budget:,.0f}). Verify if this is appropriate for the scope.",
                    actual_value=budget_total,
                    expected_value=min_budget,
                    section="budget"
                )
            return None
        
        self.rules.append(FinancialRule(
            name="minimum_budget",
            description="Check if budget meets minimum threshold",
            severity=RuleSeverity.INFO,
            check_function=check_minimum_budget
        ))
        
        # Rule 5: Budget breakdown completeness (should have major categories)
        def check_budget_completeness(budget_data: Dict[str, Any]) -> Optional[RuleViolation]:
            budget_breakdown = budget_data.get("budget_breakdown", {}) or {}
            budget_total = budget_data.get("budget_total", 0) or 0
            
            if budget_total is None or budget_total == 0:
                return None
            
            # Calculate sum of breakdown (filter out None values)
            breakdown_sum = sum(v for v in budget_breakdown.values() if v is not None)
            
            if breakdown_sum == 0:
                return RuleViolation(
                    rule_name="budget_breakdown_missing",
                    severity=RuleSeverity.ERROR,
                    message="Budget breakdown is missing or incomplete",
                    actual_value=0,
                    expected_value="Detailed breakdown",
                    section="budget"
                )
            
            # Check if breakdown accounts for most of the total (allow 5% variance)
            if abs(breakdown_sum - budget_total) / budget_total > 0.05:
                return RuleViolation(
                    rule_name="budget_mismatch",
                    severity=RuleSeverity.WARNING,
                    message=f"Budget breakdown sum ({breakdown_sum:,.0f}) does not match total budget ({budget_total:,.0f})",
                    actual_value=breakdown_sum,
                    expected_value=budget_total,
                    section="budget"
                )
            
            return None
        
        self.rules.append(FinancialRule(
            name="budget_completeness",
            description="Check if budget breakdown is complete and matches total",
            severity=RuleSeverity.WARNING,
            check_function=check_budget_completeness
        ))
    
    def validate(self, budget_data: Dict[str, Any]) -> List[RuleViolation]:
        """Validate budget data against all rules.
        
        Args:
            budget_data: Dictionary containing budget information
                - budget_total: float
                - budget_breakdown: dict with categories and amounts
                
        Returns:
            List of rule violations found
        """
        violations = []
        
        for rule in self.rules:
            try:
                violation = rule.check_function(budget_data)
                if violation:
                    violations.append(violation)
            except Exception as e:
                # Log error but continue with other rules
                print(f"Error checking rule {rule.name}: {e}")
        
        return violations
    
    def get_violations_by_severity(self, violations: List[RuleViolation], severity: RuleSeverity) -> List[RuleViolation]:
        """Filter violations by severity.
        
        Args:
            violations: List of violations
            severity: Severity level to filter
            
        Returns:
            Filtered list of violations
        """
        return [v for v in violations if v.severity == severity]
    
    def add_custom_rule(self, rule: FinancialRule):
        """Add a custom rule to the engine.
        
        Args:
            rule: FinancialRule object
        """
        self.rules.append(rule)


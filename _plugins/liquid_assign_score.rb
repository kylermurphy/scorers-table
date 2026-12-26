# frozen_string_literal: true

# Makes Liquid's `assign` tag cheap (docs/stage-6-spec.md, section 2). This is the site's one plugin.
#
# Liquid 4 adds up an "assign score" for every `{% assign %}` by walking the whole value: every list, key and
# string. `stats` (a whole season) is assigned twice on every page, so the build time grew with the square of the
# league (30 teams: over 4 minutes). The score only matters when a site sets an assign limit, and Jekyll sets
# none, so counting every value as 1 changes no output.
#
# It patches a private method of Liquid, so it is guarded:
#   * another major version of Liquid: warns and does nothing (the build is slower, never wrong);
#   * Liquid 4 without the method: stops the build, so a Gemfile update cannot silently undo this.
# tests/test_liquid_patch.py checks all three.

require "liquid"

module ScorersTable
  module CheapAssignScore
    private

    def assign_score_of(_value)
      1
    end
  end

  # True when the patch is in place. The arguments are for the tests.
  def self.patch_liquid_assign(version = Liquid::VERSION, tag = Liquid::Assign)
    unless version.start_with?("4.")
      warn "_plugins/liquid_assign_score.rb: written for Liquid 4, this is Liquid #{version}: not applied, " \
           "large sites may build slowly (see docs/stage-6-spec.md, section 2)."
      return false
    end
    unless tag.private_method_defined?(:assign_score_of)
      raise "_plugins/liquid_assign_score.rb: Liquid #{version} has no private Assign#assign_score_of to patch. " \
            "Check how this Liquid scores `assign`, then update or remove the plugin."
    end

    tag.prepend(CheapAssignScore)
    true
  end
end

ScorersTable.patch_liquid_assign
